import sys
import psycopg2
from datetime import datetime, timedelta

DB_CONN = "host=localhost dbname=meteo_cameroun user=postgres password=postgres"

def get_season(date_val):
    # Cameroon seasons (general mapping):
    # Rainy season: mid-March (month 3, day 15) to mid-November (month 11, day 15)
    # Dry season: mid-November to mid-March
    m, d = date_val.month, date_val.day
    if (m > 3 or (m == 3 and d >= 15)) and (m < 11 or (m == 11 and d <= 15)):
        return "Pluies"
    else:
        return "Sèche"

def initialize_database():
    print("Connecting to database to initialize schema...")
    try:
        conn = psycopg2.connect(DB_CONN)
        cur = conn.cursor()
    except Exception as e:
        print(f"Failed to connect to database: {e}")
        sys.exit(1)

    # 1. Execute schema.sql
    try:
        with open("schema.sql", "r") as f:
            schema_sql = f.read()
        cur.execute(schema_sql)
        conn.commit()
        print("Schema created successfully.")
    except Exception as e:
        print(f"Error executing schema.sql: {e}")
        conn.rollback()
        sys.exit(1)

    # 2. Populate dim_source_donnee
    sources = [
        ("Open-Meteo Archive", "API", "https://archive-api.open-meteo.com/v1/archive", "Haute"),
        ("Open-Meteo Realtime", "API", "https://api.open-meteo.com/v1/forecast", "Haute"),
        ("GeoNames", "Fichier ZIP", "http://download.geonames.org/export/dump/CM.zip", "Haute")
    ]
    print("Populating dim_source_donnee...")
    for nom, type_src, url, fiab in sources:
        try:
            cur.execute(
                """
                INSERT INTO dim_source_donnee (nom_source, type_source, url_ou_fichier, fiabilite)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (nom_source) DO NOTHING;
                """,
                (nom, type_src, url, fiab)
            )
        except Exception as e:
            print(f"Error inserting source {nom}: {e}")
            conn.rollback()
    conn.commit()

    # 3. Populate dim_condition_meteo
    # We map WMO weather codes (0-99) to our dimensions
    conditions = [
        # (id, libelle, categorie, est_pluvieux, intensite, description)
        (0, "Soleil", "Ciel dégagé", False, "Nulle", "Ciel complètement dégagé"),
        (1, "Clair", "Ciel dégagé", False, "Nulle", "Principalement dégagé"),
        (2, "Partiellement Nuageux", "Nuageux", False, "Nulle", "Nuages épars"),
        (3, "Couvert", "Nuageux", False, "Nulle", "Ciel complètement couvert"),
        (45, "Brouillard", "Brouillard", False, "Nulle", "Brouillard persistant"),
        (48, "Brouillard givrant", "Brouillard", False, "Nulle", "Brouillard avec dépôt de givre"),
        (51, "Bruine légère", "Précipitation", True, "Faible", "Bruine d'intensité légère"),
        (53, "Bruine modérée", "Précipitation", True, "Modérée", "Bruine d'intensité modérée"),
        (55, "Bruine dense", "Précipitation", True, "Forte", "Bruine dense"),
        (61, "Pluie faible", "Précipitation", True, "Faible", "Pluie légère continue"),
        (63, "Pluie modérée", "Précipitation", True, "Modérée", "Pluie modérée standard"),
        (65, "Pluie forte", "Précipitation", True, "Forte", "Pluie forte continue (risque d'inondation)"),
        (71, "Neige faible", "Précipitation", False, "Faible", "Chute de neige légère"),
        (73, "Neige modérée", "Précipitation", False, "Modérée", "Chute de neige modérée"),
        (75, "Neige forte", "Précipitation", False, "Forte", "Chute de neige forte"),
        (80, "Averses de pluie faibles", "Précipitation", True, "Faible", "Averses de pluie rapides et légères"),
        (81, "Averses de pluie modérées", "Précipitation", True, "Modérée", "Averses de pluie d'intensité moyenne"),
        (82, "Averses de pluie violentes", "Précipitation", True, "Forte", "Averses torrentielles (haut risque d'inondation)"),
        (95, "Orage", "Orage", True, "Modérée", "Orage avec ou sans pluie"),
        (96, "Orage avec grêle légère", "Orage avec grêle", True, "Faible", "Orage accompagné de grêle d'intensité faible"),
        (99, "Orage avec grêle forte", "Orage avec grêle", True, "Forte", "Orage violent avec fortes chutes de grêle (type Dschang)")
    ]
    print("Populating dim_condition_meteo...")
    for id_cond, lib, cat, est_pluv, inte, desc in conditions:
        try:
            # We override SERIAL behavior by inserting directly with id
            cur.execute(
                """
                INSERT INTO dim_condition_meteo (id_condition, libelle_condition, categorie, est_pluvieux, intensite, description)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (id_condition) DO UPDATE
                SET libelle_condition = EXCLUDED.libelle_condition, categorie = EXCLUDED.categorie,
                    est_pluvieux = EXCLUDED.est_pluvieux, intensite = EXCLUDED.intensite, description = EXCLUDED.description;
                """,
                (id_cond, lib, cat, est_pluv, inte, desc)
            )
        except Exception as e:
            print(f"Error inserting condition {lib}: {e}")
            conn.rollback()
    conn.commit()

    # 4. Pre-populate dim_temps with all dates from 2006 to 2026
    print("Pre-populating dim_temps (2006 to 2026)...")
    start_date = datetime(2006, 1, 1)
    end_date = datetime(2026, 12, 31)
    current_date = start_date

    batch = []
    while current_date <= end_date:
        date_str = current_date.strftime("%Y-%m-%d")
        heure_str = "00:00:00"  # For daily summary
        jour = current_date.day
        mois = current_date.month
        trimestre = (mois - 1) // 3 + 1
        annee = current_date.year
        saison = get_season(current_date)
        heure_locale = 12  # midday representation for daily
        est_week_end = current_date.weekday() in (5, 6) # 5=Sat, 6=Sun
        
        batch.append((date_str, heure_str, jour, mois, trimestre, annee, saison, heure_locale, est_week_end))
        current_date += timedelta(days=1)
        
        if len(batch) >= 1000:
            cur.executemany(
                """
                INSERT INTO dim_temps (date_complete, heure, jour, mois, trimestre, annee, saison, heure_locale, est_week_end)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (date_complete, heure) DO NOTHING;
                """,
                batch
            )
            batch = []
    
    if batch:
        cur.executemany(
            """
            INSERT INTO dim_temps (date_complete, heure, jour, mois, trimestre, annee, saison, heure_locale, est_week_end)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (date_complete, heure) DO NOTHING;
            """,
            batch
        )
    conn.commit()
    print("dim_temps populated successfully.")

    cur.close()
    conn.close()
    print("Database initialization complete!")

if __name__ == "__main__":
    initialize_database()

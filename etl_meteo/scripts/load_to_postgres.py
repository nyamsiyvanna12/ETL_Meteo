"""
load_to_postgres.py
--------------------
Chargement du jeu de donnees PROPRE (produit par clean_transform.py)
dans l'entrepot PostgreSQL, selon le schema en etoile defini dans
sql/create_schema.sql :
    dim_temps, dim_geographie, dim_condition, dim_source -> fait_mesures_meteo

Repond au besoin fonctionnel 5 : "Charger les donnees nettoyees dans
les tables de dimensions et de faits de l'entrepot."

Strategie de chargement (idempotente, peut etre relancee sans dupliquer) :
  1. Creer le schema si besoin (execute create_schema.sql)
  2. Charger/mettre a jour les dimensions (insertion si nouveau, sinon
     reutilisation de la cle existante -> "upsert" via ON CONFLICT)
  3. Charger la table de faits en reliant chaque mesure a ses cles
     de dimension (id_temps, id_geo, id_condition, id_source)
"""

import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
from sqlalchemy import create_engine, text

sys.path.append(str(Path(__file__).resolve().parent.parent / "config"))
from config import PG_CONN_STRING, PROCESSED_DIR, BASE_DIR
from logger import get_logger

logger = get_logger("load_to_postgres")

CHEMIN_SCHEMA_SQL = BASE_DIR / "sql" / "create_schema.sql"


def obtenir_dernier_fichier_propre() -> Path:
    """Retourne le fichier le plus recent dans data/processed/."""
    fichiers = sorted(PROCESSED_DIR.glob("meteo_propre_*.csv"))
    if not fichiers:
        return None
    return fichiers[-1]


def creer_schema(engine):
    """Execute le script SQL de creation du schema en etoile (idempotent : IF NOT EXISTS)."""
    logger.info("Verification / creation du schema (dimensions + table de faits)...")
    sql_script = CHEMIN_SCHEMA_SQL.read_text(encoding="utf-8")
    with engine.begin() as connexion:
        for instruction in sql_script.split(";"):
            instruction = instruction.strip()
            if instruction:
                connexion.execute(text(instruction))
    logger.info("Schema pret.")


def charger_dimension(engine, df_dimension: pd.DataFrame, table: str, colonnes_cle: list, colonnes_id: str):
    """
    Insere les valeurs distinctes d'une dimension, en ignorant les doublons deja
    presents (ON CONFLICT DO NOTHING), puis retourne un mapping {valeurs_cle: id}.
    """
    df_dimension = df_dimension.drop_duplicates(subset=colonnes_cle).copy()

    colonnes_cibles = list(df_dimension.columns)
    placeholders = ", ".join([f":{c}" for c in colonnes_cibles])
    colonnes_sql = ", ".join(colonnes_cibles)
    contrainte = ", ".join(colonnes_cle)

    requete_insertion = text(f"""
        INSERT INTO {table} ({colonnes_sql})
        VALUES ({placeholders})
        ON CONFLICT ({contrainte}) DO NOTHING
    """)

    with engine.begin() as connexion:
        for _, ligne in df_dimension.iterrows():
            connexion.execute(requete_insertion, ligne.to_dict())

    # Re-lecture complete de la dimension pour obtenir tous les id (existants + nouveaux)
    requete_lecture = text(f"SELECT {colonnes_id}, {colonnes_sql} FROM {table}")
    with engine.begin() as connexion:
        resultat = connexion.execute(requete_lecture).fetchall()

    df_table_complete = pd.DataFrame(resultat, columns=[colonnes_id] + colonnes_cibles)
    logger.info(f"Dimension '{table}' : {len(df_dimension)} valeur(s) traitee(s), {len(df_table_complete)} ligne(s) en base au total")
    return df_table_complete


def main():
    logger.info("=== DEBUT chargement PostgreSQL ===")

    chemin_fichier = obtenir_dernier_fichier_propre()
    if chemin_fichier is None:
        logger.error("Aucun fichier propre trouve dans data/processed/. Lance d'abord clean_transform.py.")
        return

    logger.info(f"Chargement du fichier source : {chemin_fichier.name}")
    df = pd.read_csv(chemin_fichier, parse_dates=["date_heure"])
    logger.info(f"{len(df)} lignes a charger")

    try:
        engine = create_engine(PG_CONN_STRING)
        # Test de connexion immediat pour echouer vite avec un message clair
        with engine.connect() as connexion:
            connexion.execute(text("SELECT 1"))
    except Exception as erreur:
        logger.error(
            f"Impossible de se connecter a PostgreSQL : {erreur}\n"
            "Verifie que PostgreSQL est demarre et que les parametres dans .env sont corrects "
            "(PG_HOST, PG_PORT, PG_DATABASE, PG_USER, PG_PASSWORD)."
        )
        return

    creer_schema(engine)

    # ---------- Dimension TEMPS ----------
    df_temps_brut = df[["date_heure", "jour", "mois", "trimestre", "annee", "saison", "heure_locale", "est_week_end"]]
    dim_temps = charger_dimension(engine, df_temps_brut, "dim_temps", ["date_heure"], "id_temps")

    # ---------- Dimension GEOGRAPHIE ----------
    df_geo_brut = df[["ville", "region", "pays", "latitude", "longitude", "altitude", "fuseau_horaire"]]
    dim_geo = charger_dimension(engine, df_geo_brut, "dim_geographie", ["ville", "latitude", "longitude"], "id_geo")

    # ---------- Dimension CONDITION ----------
    df_condition_brut = df[["libelle_condition", "est_pluvieux", "intensite_condition", "description_condition"]].rename(
        columns={
            "libelle_condition": "libelle",
            "intensite_condition": "intensite",
            "description_condition": "description",
        }
    )
    dim_condition = charger_dimension(
        engine, df_condition_brut, "dim_condition", ["libelle", "intensite", "description"], "id_condition"
    )

    # ---------- Dimension SOURCE ----------
    df_source_brut = df[["nom_source", "type_source", "url_ou_fichier", "fiabilite"]]
    dim_source = charger_dimension(engine, df_source_brut, "dim_source", ["nom_source", "type_source"], "id_source")

    # ---------- Jointures pour retrouver les cles de dimension ----------
    logger.info("Association des mesures aux cles de dimension...")

    df = df.merge(dim_temps, on=["date_heure", "jour", "mois", "trimestre", "annee", "saison", "heure_locale", "est_week_end"], how="left")
    df = df.merge(dim_geo, on=["ville", "region", "pays", "latitude", "longitude", "altitude", "fuseau_horaire"], how="left")
    df = df.merge(
        dim_condition.rename(columns={"libelle": "libelle_condition", "intensite": "intensite_condition", "description": "description_condition"}),
        on=["libelle_condition", "est_pluvieux", "intensite_condition", "description_condition"],
        how="left",
    )
    df = df.merge(dim_source, on=["nom_source", "type_source", "url_ou_fichier", "fiabilite"], how="left")

    nb_sans_cle = df[["id_temps", "id_geo", "id_source"]].isna().any(axis=1).sum()
    if nb_sans_cle > 0:
        logger.warning(f"{nb_sans_cle} ligne(s) n'ont pas pu etre associees a une cle de dimension et seront ignorees.")
    df = df.dropna(subset=["id_temps", "id_geo", "id_source"])

    # ---------- Chargement TABLE DE FAITS ----------
    colonnes_faits = [
        "id_temps", "id_geo", "id_condition", "id_source",
        "temperature", "temperature_min", "temperature_max", "humidite", "pression",
        "vitesse_vent", "direction_vent", "precipitation", "couverture_nuageuse", "visibilite",
    ]
    df_faits = df[colonnes_faits].copy()
    for col in ["id_temps", "id_geo", "id_source"]:
        df_faits[col] = df_faits[col].astype(int)
    df_faits["id_condition"] = df_faits["id_condition"].astype("Int64")  # accepte NaN

    requete_insertion_faits = text("""
        INSERT INTO fait_mesures_meteo
            (id_temps, id_geo, id_condition, id_source, temperature, temperature_min,
             temperature_max, humidite, pression, vitesse_vent, direction_vent,
             precipitation, couverture_nuageuse, visibilite)
        VALUES
            (:id_temps, :id_geo, :id_condition, :id_source, :temperature, :temperature_min,
             :temperature_max, :humidite, :pression, :vitesse_vent, :direction_vent,
             :precipitation, :couverture_nuageuse, :visibilite)
        ON CONFLICT (id_temps, id_geo, id_source) DO UPDATE SET
            temperature = EXCLUDED.temperature,
            temperature_min = EXCLUDED.temperature_min,
            temperature_max = EXCLUDED.temperature_max,
            humidite = EXCLUDED.humidite,
            pression = EXCLUDED.pression,
            vitesse_vent = EXCLUDED.vitesse_vent,
            direction_vent = EXCLUDED.direction_vent,
            precipitation = EXCLUDED.precipitation,
            couverture_nuageuse = EXCLUDED.couverture_nuageuse,
            visibilite = EXCLUDED.visibilite
    """)

    with engine.begin() as connexion:
        for _, ligne in df_faits.iterrows():
            ligne_dict = ligne.where(pd.notna(ligne), None).to_dict()
            connexion.execute(requete_insertion_faits, ligne_dict)

    logger.info(f"Chargement termine : {len(df_faits)} mesures inserees/mises a jour dans fait_mesures_meteo")
    logger.info("=== FIN chargement PostgreSQL ===")


if __name__ == "__main__":
    main()

import os
from datetime import datetime
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
import psycopg2
import requests

app = FastAPI(
    title="Weather Data Warehouse - Cameroon",
    description="API port to retrieve historical and real-time meteorological data for Cameroon.",
    version="1.0"
)

DB_CONN = "host=localhost dbname=meteo_cameroun user=postgres password=postgres"

# Cameroon seasons mapping
def get_season(date_val):
    m, d = date_val.month, date_val.day
    if (m > 3 or (m == 3 and d >= 15)) and (m < 11 or (m == 11 and d <= 15)):
        return "Pluies"
    else:
        return "Sèche"

def get_db_connection():
    try:
        return psycopg2.connect(DB_CONN)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection error: {e}")

@app.get("/", response_class=HTMLResponse)
def root():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Fetch stats
    cur.execute("SELECT COUNT(*) FROM dim_lieu;")
    num_locations = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(*) FROM fact_mesures_meteo;")
    num_measures = cur.fetchone()[0]
    
    cur.execute("SELECT MIN(date_complete), MAX(date_complete) FROM dim_temps dt JOIN fact_mesures_meteo f ON dt.id_temps = f.id_temps;")
    date_min, date_max = cur.fetchone()
    
    cur.close()
    conn.close()
    
    date_min_str = date_min.strftime("%Y-%m-%d") if date_min else "N/A"
    date_max_str = date_max.strftime("%Y-%m-%d") if date_max else "N/A"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Weather Warehouse Cameroon</title>
        <meta charset="utf-8">
        <style>
            body {{
                font-family: 'Outfit', 'Inter', sans-serif;
                background: linear-gradient(135deg, #0f172a, #1e293b);
                color: #f1f5f9;
                margin: 0;
                padding: 40px;
                display: flex;
                flex-direction: column;
                align-items: center;
                min-height: 100vh;
            }}
            .container {{
                background: rgba(255, 255, 255, 0.05);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 16px;
                padding: 40px;
                max-width: 800px;
                width: 100%;
                box-shadow: 0 10px 30px rgba(0,0,0,0.5);
            }}
            h1 {{
                color: #38bdf8;
                margin-top: 0;
                font-size: 2.5rem;
                text-align: center;
                background: linear-gradient(to right, #38bdf8, #818cf8);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }}
            p {{
                line-height: 1.6;
                color: #cbd5e1;
            }}
            .stats {{
                display: grid;
                grid-template-columns: 1fr 1fr;
                gap: 20px;
                margin: 30px 0;
            }}
            .card {{
                background: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.05);
                border-radius: 12px;
                padding: 20px;
                text-align: center;
                transition: transform 0.2s;
            }}
            .card:hover {{
                transform: translateY(-2px);
                border-color: #38bdf8;
            }}
            .number {{
                font-size: 2rem;
                font-weight: bold;
                color: #38bdf8;
                margin-bottom: 5px;
            }}
            .label {{
                font-size: 0.9rem;
                color: #94a3b8;
                text-transform: uppercase;
                letter-spacing: 0.05em;
            }}
            .btn-group {{
                display: flex;
                justify-content: center;
                gap: 15px;
                margin-top: 30px;
            }}
            .btn {{
                background: #38bdf8;
                color: #0f172a;
                text-decoration: none;
                padding: 12px 24px;
                border-radius: 8px;
                font-weight: bold;
                transition: background 0.2s;
            }}
            .btn:hover {{
                background: #0ea5e9;
            }}
            .btn-secondary {{
                background: transparent;
                color: #38bdf8;
                border: 2px solid #38bdf8;
            }}
            .btn-secondary:hover {{
                background: rgba(56, 189, 248, 0.1);
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Entrepôt de Données Météo - Cameroun</h1>
            <p>
                Bienvenue sur l'API de l'entrepôt de données météorologiques du Cameroun. Ce système centralise
                les observations géographiques (via GeoNames) et climatiques de 2006 à 2026 (via Open-Meteo).
            </p>
            
            <div class="stats">
                <div class="card">
                    <div class="number">{num_locations:,}</div>
                    <div class="label">Villes / Localités (dim_lieu)</div>
                </div>
                <div class="card">
                    <div class="number">{num_measures:,}</div>
                    <div class="label">Observations en base</div>
                </div>
                <div class="card" style="grid-column: span 2;">
                    <div class="number" style="font-size: 1.3rem; color: #818cf8;">{date_min_str} &nbsp;&rarr;&nbsp; {date_max_str}</div>
                    <div class="label">Plage historique chargée</div>
                </div>
            </div>

            <div class="btn-group">
                <a href="/docs" class="btn">Consulter la Doc Interactive (Swagger)</a>
                <a href="/locations?limit=5" class="btn btn-secondary" target="_blank">Voir des Villes</a>
            </div>
        </div>
    </body>
    </html>
    """
    return html_content

@app.get("/locations")
def get_locations(
    limit: int = Query(50, ge=1, le=1000),
    region: str = None,
    ville: str = None
):
    conn = get_db_connection()
    cur = conn.cursor()
    
    query = "SELECT id_lieu, ville, region, pays, latitude, longitude, altitude, fuseau_horaire FROM dim_lieu WHERE 1=1"
    params = []
    
    if region:
        query += " AND region ILIKE %s"
        params.append(f"%{region}%")
    if ville:
        query += " AND ville ILIKE %s"
        params.append(f"%{ville}%")
        
    query += " ORDER BY ville LIMIT %s;"
    params.append(limit)
    
    cur.execute(query, tuple(params))
    rows = cur.fetchall()
    
    results = []
    for r in rows:
        results.append({
            "id_lieu": r[0],
            "ville": r[1],
            "region": r[2],
            "pays": r[3],
            "latitude": float(r[4]),
            "longitude": float(r[5]),
            "altitude": float(r[6]) if r[6] is not None else None,
            "fuseau_horaire": r[7]
        })
        
    cur.close()
    conn.close()
    return results

@app.get("/weather/historical")
def get_historical_weather(
    id_lieu: int,
    start_date: str = Query("2006-01-01", description="Format YYYY-MM-DD"),
    end_date: str = Query("2026-06-26", description="Format YYYY-MM-DD")
):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Verify location exists
    cur.execute("SELECT ville, region, latitude, longitude FROM dim_lieu WHERE id_lieu = %s;", (id_lieu,))
    loc = cur.fetchone()
    if not loc:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="Location not found in dim_lieu.")
    
    ville, region, lat, lon = loc

    # Query measurements
    query = """
        SELECT dt.date_complete, dt.heure, f.temperature, f.temperature_min, f.temperature_max,
               f.vent, f.direction_vent, f.precipitation, c.libelle_condition, c.categorie, s.nom_source
        FROM fact_mesures_meteo f
        JOIN dim_temps dt ON f.id_temps = dt.id_temps
        JOIN dim_source_donnee s ON f.id_source = s.id_source
        LEFT JOIN dim_condition_meteo c ON f.id_condition = c.id_condition
        WHERE f.id_lieu = %s AND dt.date_complete BETWEEN %s AND %s
        ORDER BY dt.date_complete, dt.heure;
    """
    
    cur.execute(query, (id_lieu, start_date, end_date))
    rows = cur.fetchall()
    
    measures = []
    for r in rows:
        measures.append({
            "date": r[0].strftime("%Y-%m-%d"),
            "heure": r[1].strftime("%H:%M:%S") if r[1] else None,
            "temperature_moyenne": float(r[2]) if r[2] is not None else None,
            "temperature_min": float(r[3]) if r[3] is not None else None,
            "temperature_max": float(r[4]) if r[4] is not None else None,
            "vitesse_vent": float(r[5]) if r[5] is not None else None,
            "direction_vent": r[6],
            "precipitation": float(r[7]) if r[7] is not None else None,
            "condition": r[8],
            "condition_categorie": r[9],
            "source": r[10]
        })
        
    cur.close()
    conn.close()
    
    return {
        "id_lieu": id_lieu,
        "ville": ville,
        "region": region,
        "latitude": float(lat),
        "longitude": float(lon),
        "observations_count": len(measures),
        "data": measures
    }

@app.get("/weather/realtime")
def get_realtime_weather(id_lieu: int):
    conn = get_db_connection()
    cur = conn.cursor()
    
    # 1. Fetch location details
    cur.execute("SELECT id_lieu, ville, region, latitude, longitude, fuseau_horaire FROM dim_lieu WHERE id_lieu = %s;", (id_lieu,))
    loc = cur.fetchone()
    if not loc:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="Location not found in dim_lieu.")
    
    id_lieu, ville, region, lat, lon, fuseau = loc

    # 2. Get Open-Meteo Realtime Source ID
    cur.execute("SELECT id_source FROM dim_source_donnee WHERE nom_source = 'Open-Meteo Realtime';")
    source_row = cur.fetchone()
    if source_row:
        source_id = source_row[0]
    else:
        # Fallback
        cur.execute(
            """
            INSERT INTO dim_source_donnee (nom_source, type_source, url_ou_fichier, fiabilite)
            VALUES ('Open-Meteo Realtime', 'API', 'https://api.open-meteo.com/v1/forecast', 'Haute')
            RETURNING id_source;
            """
        )
        source_id = cur.fetchone()[0]

    # 3. Call Open-Meteo Forecast API for current weather
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": float(lat),
        "longitude": float(lon),
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,cloud_cover,pressure_msl,wind_speed_10m,wind_direction_10m",
        "timezone": fuseau if fuseau else "Africa/Douala"
    }

    try:
        res = requests.get(url, params=params, timeout=10)
        res.raise_for_status()
        data = res.json()
    except Exception as e:
        cur.close()
        conn.close()
        raise HTTPException(status_code=502, detail=f"Failed to fetch data from Open-Meteo: {e}")

    if "current" not in data:
        cur.close()
        conn.close()
        raise HTTPException(status_code=502, detail="No current weather data returned from Open-Meteo.")

    current = data["current"]
    
    # 4. Parse time and insert/get dim_temps
    # Open-Meteo returns time in ISO format (e.g., "2026-06-26T14:00")
    dt_val = datetime.strptime(current["time"], "%Y-%m-%dT%H:%M")
    date_complete = dt_val.strftime("%Y-%m-%d")
    heure = dt_val.strftime("%H:%M:%S")
    
    # Check if this exact timestamp exists in dim_temps
    cur.execute("SELECT id_temps FROM dim_temps WHERE date_complete = %s AND heure = %s;", (date_complete, heure))
    temps_row = cur.fetchone()
    if temps_row:
        id_temps = temps_row[0]
    else:
        # Create a new time record
        jour = dt_val.day
        mois = dt_val.month
        trimestre = (mois - 1) // 3 + 1
        annee = dt_val.year
        saison = get_season(dt_val)
        heure_locale = dt_val.hour
        est_week_end = dt_val.weekday() in (5, 6)
        
        cur.execute(
            """
            INSERT INTO dim_temps (date_complete, heure, jour, mois, trimestre, annee, saison, heure_locale, est_week_end)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (date_complete, heure) DO UPDATE SET heure_locale = EXCLUDED.heure_locale
            RETURNING id_temps;
            """,
            (date_complete, heure, jour, mois, trimestre, annee, saison, heure_locale, est_week_end)
        )
        id_temps = cur.fetchone()[0]

    # 5. Extract weather variables
    temp = float(current["temperature_2m"])
    humidite = float(current["relative_humidity_2m"])
    pression = float(current["pressure_msl"])
    vent = float(current["wind_speed_10m"])
    wind_dir = int(current["wind_direction_10m"])
    precip = float(current["precipitation"])
    cloud_cover = float(current["cloud_cover"])
    weather_code = int(current["weather_code"])

    # 6. Insert observation in fact_mesures_meteo
    cur.execute(
        """
        INSERT INTO fact_mesures_meteo (
            id_temps, id_lieu, id_condition, id_source,
            temperature, temperature_min, temperature_max,
            humidite, pression, vent, direction_vent, precipitation, couverture_nuageuse, visibilite
        )
        VALUES (%s, %s, %s, %s, %s, NULL, NULL, %s, %s, %s, %s, %s, %s, NULL)
        ON CONFLICT (id_temps, id_lieu, id_source) DO UPDATE
        SET temperature = EXCLUDED.temperature,
            humidite = EXCLUDED.humidite,
            pression = EXCLUDED.pression,
            vent = EXCLUDED.vent,
            direction_vent = EXCLUDED.direction_vent,
            precipitation = EXCLUDED.precipitation,
            couverture_nuageuse = EXCLUDED.couverture_nuageuse,
            id_condition = EXCLUDED.id_condition
        RETURNING id_mesure;
        """,
        (id_temps, id_lieu, weather_code, source_id, temp, humidite, pression, vent, wind_dir, precip, cloud_cover)
    )
    id_mesure = cur.fetchone()[0]
    conn.commit()

    # Get condition label
    cur.execute("SELECT libelle_condition, categorie FROM dim_condition_meteo WHERE id_condition = %s;", (weather_code,))
    cond_row = cur.fetchone()
    cond_lbl = cond_row[0] if cond_row else "Inconnue"
    cond_cat = cond_row[1] if cond_row else "Inconnue"

    cur.close()
    conn.close()

    return {
        "message": "Real-time weather retrieved and saved to database successfully.",
        "id_mesure": id_mesure,
        "location": {
            "id_lieu": id_lieu,
            "ville": ville,
            "region": region,
            "latitude": float(lat),
            "longitude": float(lon)
        },
        "observation": {
            "date": date_complete,
            "heure": heure,
            "temperature_celsius": temp,
            "humidite_pourcentage": humidite,
            "pression_hpa": pression,
            "vent_kmh": vent,
            "direction_vent_degres": wind_dir,
            "precipitation_mm": precip,
            "couverture_nuageuse_pourcentage": cloud_cover,
            "condition": cond_lbl,
            "condition_categorie": cond_cat,
            "source": "Open-Meteo Realtime"
        }
    }

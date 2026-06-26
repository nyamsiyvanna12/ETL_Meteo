import sys
import argparse
import requests
import psycopg2
from datetime import datetime

# Database connection parameter
DB_CONN = "host=localhost dbname=meteo_cameroun user=postgres password=postgres"

def get_source_id(cur, source_name="Open-Meteo Archive"):
    cur.execute("SELECT id_source FROM dim_source_donnee WHERE nom_source = %s;", (source_name,))
    row = cur.fetchone()
    if row:
        return row[0]
    else:
        # Fallback in case it wasn't pre-populated
        cur.execute(
            """
            INSERT INTO dim_source_donnee (nom_source, type_source, url_ou_fichier, fiabilite)
            VALUES (%s, 'API', 'https://archive-api.open-meteo.com/v1/archive', 'Haute')
            RETURNING id_source;
            """,
            (source_name,)
        )
        return cur.fetchone()[0]

def load_time_dimension_cache(cur):
    print("Loading time dimension cache from database...")
    cur.execute("SELECT id_temps, date_complete, heure FROM dim_temps;")
    cache = {}
    for id_temps, date_complete, heure in cur.fetchall():
        # Date is returned as a datetime.date object
        date_str = date_complete.strftime("%Y-%m-%d")
        heure_str = heure.strftime("%H:%M:%S") if heure else "00:00:00"
        cache[(date_str, heure_str)] = id_temps
    print(f"Loaded {len(cache)} dates into cache.")
    return cache

def run_etl(start_date, end_date, limit_locations, batch_size):
    print(f"Starting Weather ETL Pipeline from {start_date} to {end_date}...")
    
    # Connect to db
    try:
        conn = psycopg2.connect(DB_CONN)
        cur = conn.cursor()
    except Exception as e:
        print(f"Failed to connect to database: {e}")
        return

    # Get source ID
    source_id = get_source_id(cur, "Open-Meteo Archive")
    
    # Load time cache
    time_cache = load_time_dimension_cache(cur)
    if not time_cache:
        print("Warning: time dimension is empty! Run init_db.py first.")
        cur.close()
        conn.close()
        return

    # Fetch locations to process
    print("Fetching locations from dim_lieu...")
    if limit_locations:
        cur.execute("SELECT id_lieu, ville, latitude, longitude FROM dim_lieu LIMIT %s;", (limit_locations,))
    else:
        cur.execute("SELECT id_lieu, ville, latitude, longitude FROM dim_lieu;")
    
    locations = cur.fetchall()
    print(f"Found {len(locations)} locations to process.")

    # Process in batches
    total_inserted = 0
    total_locations_processed = 0

    for i in range(0, len(locations), batch_size):
        batch = locations[i:i+batch_size]
        latitudes = ",".join(str(loc[2]) for loc in batch)
        longitudes = ",".join(str(loc[3]) for loc in batch)
        
        url = "https://archive-api.open-meteo.com/v1/archive"
        params = {
            "latitude": latitudes,
            "longitude": longitudes,
            "start_date": start_date,
            "end_date": end_date,
            "daily": "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum,wind_speed_10m_max,wind_direction_10m_dominant,weather_code",
            "timezone": "Africa/Douala"
        }
        
        print(f"Fetching weather data for batch {i//batch_size + 1} ({len(batch)} locations)...")
        try:
            res = requests.get(url, params=params, timeout=60)
            res.raise_for_status()
            data = res.json()
        except Exception as e:
            print(f"Error fetching data from Open-Meteo for batch starting with {batch[0][1]}: {e}")
            continue

        # If only one location is returned, Open-Meteo returns a single dict instead of a list
        if isinstance(data, dict):
            data_list = [data]
        else:
            data_list = data

        # Check if length matches
        if len(data_list) != len(batch):
            print(f"Mismatch in returned data size! Expected {len(batch)}, got {len(data_list)}")
            # Sometimes Open-Meteo returns a single dict if we pass multiple identical coordinates or other reasons.
            # We'll map them by checking indices, but normally it's 1-to-1.

        for idx, location_data in enumerate(data_list):
            if idx >= len(batch):
                break
            id_lieu, ville, lat, lon = batch[idx]
            
            if "daily" not in location_data:
                print(f"No daily weather data returned for {ville} (lat: {lat}, lon: {lon})")
                continue
            
            daily = location_data["daily"]
            times = daily.get("time", [])
            temp_maxs = daily.get("temperature_2m_max", [])
            temp_mins = daily.get("temperature_2m_min", [])
            temp_means = daily.get("temperature_2m_mean", [])
            precips = daily.get("precipitation_sum", [])
            wind_speeds = daily.get("wind_speed_10m_max", [])
            wind_dirs = daily.get("wind_direction_10m_dominant", [])
            weather_codes = daily.get("weather_code", [])

            records = []
            for t_idx, date_str in enumerate(times):
                # Lookup id_temps in cache
                id_temps = time_cache.get((date_str, "00:00:00"))
                if not id_temps:
                    # Skip if date is out of pre-populated range (2006 to 2026)
                    continue
                
                # Extract values, convert to floats (handle None/null)
                temp = temp_means[t_idx] if t_idx < len(temp_means) and temp_means[t_idx] is not None else None
                temp_min = temp_mins[t_idx] if t_idx < len(temp_mins) and temp_mins[t_idx] is not None else None
                temp_max = temp_maxs[t_idx] if t_idx < len(temp_maxs) and temp_maxs[t_idx] is not None else None
                precip = precips[t_idx] if t_idx < len(precips) and precips[t_idx] is not None else None
                vent = wind_speeds[t_idx] if t_idx < len(wind_speeds) and wind_speeds[t_idx] is not None else None
                
                wind_dir = None
                if t_idx < len(wind_dirs) and wind_dirs[t_idx] is not None:
                    try:
                        wind_dir = int(wind_dirs[t_idx])
                    except ValueError:
                        pass
                
                # Weather code maps directly to id_condition (prepopulated)
                id_condition = None
                if t_idx < len(weather_codes) and weather_codes[t_idx] is not None:
                    id_condition = int(weather_codes[t_idx])

                # Build record
                # Columns: id_temps, id_lieu, id_condition, id_source, temperature, temperature_min, temperature_max,
                #          humidite, pression, vent, direction_vent, precipitation, couverture_nuageuse, visibilite
                # We leave humidite, pression, couverture_nuageuse, visibilite as None (NULL) for archive daily data
                records.append((
                    id_temps, id_lieu, id_condition, source_id,
                    temp, temp_min, temp_max,
                    None, None, vent, wind_dir, precip, None, None
                ))

            # Bulk insert records for this location
            if records:
                try:
                    cur.executemany(
                        """
                        INSERT INTO fact_mesures_meteo (
                            id_temps, id_lieu, id_condition, id_source,
                            temperature, temperature_min, temperature_max,
                            humidite, pression, vent, direction_vent, precipitation, couverture_nuageuse, visibilite
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (id_temps, id_lieu, id_source) DO UPDATE
                        SET temperature = EXCLUDED.temperature,
                            temperature_min = EXCLUDED.temperature_min,
                            temperature_max = EXCLUDED.temperature_max,
                            vent = EXCLUDED.vent,
                            direction_vent = EXCLUDED.direction_vent,
                            precipitation = EXCLUDED.precipitation,
                            id_condition = EXCLUDED.id_condition;
                        """,
                        records
                    )
                    conn.commit()
                    total_inserted += len(records)
                    total_locations_processed += 1
                except Exception as e:
                    print(f"Database insertion error for {ville}: {e}")
                    conn.rollback()
            
            print(f"Loaded {len(records)} weather records for {ville}.")

    cur.close()
    conn.close()
    print("ETL complete!")
    print(f"Successfully processed {total_locations_processed} locations.")
    print(f"Inserted/updated {total_inserted} total daily measures in fact_mesures_meteo.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Weather Warehouse ETL script for Cameroon.")
    parser.add_argument("--start", default="2006-01-01", help="Start date (YYYY-MM-DD), must be >= 2006-01-01")
    parser.add_argument("--end", default="2026-06-26", help="End date (YYYY-MM-DD), must be <= 2026-12-31")
    parser.add_argument("--limit", type=int, default=5, help="Limit number of locations to process (default 5 for test, set to 0 for all)")
    parser.add_argument("--batch-size", type=int, default=20, help="Number of locations per API request (default 20)")
    
    args = parser.parse_args()
    
    # Set limit to None if 0
    limit = args.limit if args.limit > 0 else None
    
    run_etl(args.start, args.end, limit, args.batch_size)

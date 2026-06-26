import os
import sys
import psycopg2

# Database connection parameter
DB_CONN = "host=localhost dbname=meteo_cameroun user=postgres password=postgres"

# Mapping from GeoNames admin1 codes to Cameroon region names in French
REGIONS_MAP = {
    '04': 'Est',
    '05': 'Littoral',
    '07': 'Nord-Ouest',
    '08': 'Ouest',
    '09': 'Sud-Ouest',
    '10': 'Adamaoua',
    '11': 'Centre',
    '12': 'Extrême-Nord',
    '13': 'Nord',
    '14': 'Sud'
}

def load_geonames_locations(filepath="../CM.txt"):
    if not os.path.exists(filepath):
        print(f"Error: GeoNames file not found at {filepath}")
        return

    print("Connecting to the database...")
    try:
        conn = psycopg2.connect(DB_CONN)
        cur = conn.cursor()
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    print("Reading locations from GeoNames dataset...")
    count = 0
    skipped = 0
    inserted = 0

    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            count += 1
            parts = line.strip('\n').split('\t')
            if len(parts) < 18:
                skipped += 1
                continue
            
            # Fields:
            # 0: geonameid
            # 1: name
            # 4: latitude
            # 5: longitude
            # 6: feature class
            # 8: country code
            # 10: admin1 code
            # 15: elevation
            # 16: dem (digital elevation model)
            # 17: timezone
            
            feat_class = parts[6]
            country_code = parts[8]
            
            # Filter: country code 'CM' and feature class 'P' (populated place)
            if country_code == 'CM' and feat_class == 'P':
                ville = parts[1]
                latitude = float(parts[4])
                longitude = float(parts[5])
                
                admin1 = parts[10]
                region = REGIONS_MAP.get(admin1, 'Inconnue')
                
                pays = "Cameroun"
                
                # Altitude: use elevation, fallback to dem
                altitude_str = parts[15]
                dem_str = parts[16]
                
                altitude = None
                try:
                    if altitude_str and int(altitude_str) > 0:
                        altitude = float(altitude_str)
                    elif dem_str and int(dem_str) > -9999:
                        altitude = float(dem_str)
                except ValueError:
                    pass
                
                timezone = parts[17] if parts[17] else "Africa/Douala"
                
                # Insert into dim_lieu
                try:
                    cur.execute(
                        """
                        INSERT INTO dim_lieu (ville, region, pays, latitude, longitude, altitude, fuseau_horaire)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (latitude, longitude) DO UPDATE 
                        SET ville = EXCLUDED.ville, region = EXCLUDED.region, altitude = EXCLUDED.altitude, fuseau_horaire = EXCLUDED.fuseau_horaire;
                        """,
                        (ville, region, pays, latitude, longitude, altitude, timezone)
                    )
                    inserted += 1
                except Exception as e:
                    print(f"Error inserting {ville}: {e}")
                    conn.rollback()
                    continue

    conn.commit()
    cur.close()
    conn.close()
    print(f"Finished processing. Total processed lines: {count}")
    print(f"Skipped (non-populated/short): {skipped}")
    print(f"Successfully loaded/updated locations in dim_lieu: {inserted}")

if __name__ == "__main__":
    filepath = "../CM.txt"
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
    load_geonames_locations(filepath)

"""
Import geographic sample data from CSV into the SQLite database.
Pure Python standard library — no openpyxl required.

Usage:
    cd backend
    python3 import_geo_csv.py
"""

import sqlite3
import csv

DB_PATH = "plantsnpdb.sqlite"
CSV_PATH = "geo_data.csv"


def parse_float(value):
    if value is None or value.strip() == "" or value.strip() == "NA":
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def main():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS geo_samples (
            id INTEGER PRIMARY KEY,
            species_latin TEXT,
            sample_name TEXT,
            latitude REAL,
            longitude REAL,
            country TEXT,
            elevation REAL,
            bio1 REAL,
            bio12 REAL
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_geo_species ON geo_samples(species_latin)")

    # Clear existing geo data to avoid duplicates on re-import
    c.execute("DELETE FROM geo_samples")

    batch = []
    inserted = 0

    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) < 22:
                continue

            species = row[3]   # Col 3: Species (latin name)
            sample = row[4]    # Col 4: Sample name
            lat_raw = row[5]   # Col 5: Latitude
            lon_raw = row[6]   # Col 6: Longitude
            country = row[8]   # Col 8: Country
            elev_raw = row[9]  # Col 9: Elevation
            bio1_raw = row[10] # Col 10: Bio1
            bio12_raw = row[21] # Col 21: Bio12

            if not species:
                continue

            lat = parse_float(lat_raw)
            lon = parse_float(lon_raw)

            if lat is None or lon is None:
                continue

            elevation = parse_float(elev_raw)
            bio1 = parse_float(bio1_raw)
            bio12 = parse_float(bio12_raw)

            batch.append((species, sample, lat, lon, country, elevation, bio1, bio12))
            inserted += 1

            if len(batch) >= 5000:
                c.executemany(
                    """INSERT INTO geo_samples
                       (species_latin, sample_name, latitude, longitude, country, elevation, bio1, bio12)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    batch,
                )
                conn.commit()
                batch = []

    if batch:
        c.executemany(
            """INSERT INTO geo_samples
               (species_latin, sample_name, latitude, longitude, country, elevation, bio1, bio12)
               VALUES (?,?,?,?,?,?,?,?)""",
            batch,
        )
        conn.commit()

    conn.close()
    print(f"Imported {inserted} geo sample rows into {DB_PATH}")


if __name__ == "__main__":
    main()

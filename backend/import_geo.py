"""
Import geographic sample data from Supplementary Table S4 into the SQLite database.

Usage:
    cd backend
    GEO_XLSX=/path/to/table.xlsx python import_geo.py

Reads the Excel file, creates the geo_samples table, and imports all valid rows
(skipping rows where latitude or longitude is "NA" or not parseable).
"""

import os
import sqlite3
import openpyxl

DB_PATH = os.environ.get("DB_PATH", "plantsnpdb.sqlite")
EXCEL_PATH = os.environ.get("GEO_XLSX", "Supplementary Table S4.xlsx")
SHEET_NAME = "Table S4"


def create_table(conn: sqlite3.Connection) -> None:
    """Create the geo_samples table and index if they don't exist."""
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
    c.execute(
        "CREATE INDEX IF NOT EXISTS idx_geo_species ON geo_samples(species_latin)"
    )
    conn.commit()


def parse_float(value) -> float | None:
    """Parse a value to float, returning None for 'NA' or unparseable values."""
    if value is None or value == "NA":
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def import_data(conn: sqlite3.Connection) -> int:
    """Read the Excel file and insert valid geo rows. Returns count of inserted rows."""
    wb = openpyxl.load_workbook(EXCEL_PATH, read_only=True)
    ws = wb[SHEET_NAME]

    c = conn.cursor()
    inserted = 0
    batch = []

    for row in ws.iter_rows(min_row=3, values_only=True):
        species = row[3]   # Col 3: Species (latin name)
        sample = row[4]    # Col 4: Sample name
        lat_raw = row[5]   # Col 5: Latitude(N)
        lon_raw = row[6]   # Col 6: Longitude(E)
        country = row[8]   # Col 8: Country
        elev_raw = row[9]  # Col 9: Elevation
        bio1_raw = row[10] # Col 10: Bio1
        bio12_raw = row[21]  # Col 21: Bio12

        # Skip rows without species name
        if not species:
            continue

        lat = parse_float(lat_raw)
        lon = parse_float(lon_raw)

        # Skip rows where lat/lon are NA or unparseable
        if lat is None or lon is None:
            continue

        elevation = parse_float(elev_raw)
        bio1 = parse_float(bio1_raw)
        bio12 = parse_float(bio12_raw)

        batch.append((species, sample, lat, lon, country, elevation, bio1, bio12))
        inserted += 1

        # Batch insert every 5000 rows
        if len(batch) >= 5000:
            c.executemany(
                """INSERT INTO geo_samples
                   (species_latin, sample_name, latitude, longitude, country, elevation, bio1, bio12)
                   VALUES (?,?,?,?,?,?,?,?)""",
                batch,
            )
            conn.commit()
            batch = []

    # Insert remaining rows
    if batch:
        c.executemany(
            """INSERT INTO geo_samples
               (species_latin, sample_name, latitude, longitude, country, elevation, bio1, bio12)
               VALUES (?,?,?,?,?,?,?,?)""",
            batch,
        )
        conn.commit()

    wb.close()
    return inserted


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    try:
        create_table(conn)
        count = import_data(conn)
        print(f"Imported {count} geo sample rows into {DB_PATH}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()

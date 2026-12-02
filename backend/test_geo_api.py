"""
Tests for geo data import + API endpoint.
Run with: python -m pytest test_geo_api.py -v
"""

import gzip
import sqlite3

import openpyxl
import pytest
from fastapi.testclient import TestClient

from app import db
from app.infra.vcf import scan_site
from app.tasks import pipeline_db
import import_geo


@pytest.mark.parametrize("ending", ["\n", "\r\n"])
def test_last_vcf_sample_keeps_its_gt(tmp_path, ending):
    vcf = tmp_path / "samples.vcf.gz"
    with gzip.open(vcf, "wb") as handle:
        handle.write(("chr1\t7\t.\tA\tG\t.\tPASS\t.\tGT\t0/0\t1/1" + ending).encode())
    assert scan_site(str(vcf), "chr1", 7) == ("A", "G", ["0/0", "1/1"])


# ──────────────────────────────────────────────
# Fixtures
# ──────────────────────────────────────────────

@pytest.fixture()
def test_db(tmp_path):
    """Create a temporary SQLite database with species + geo_samples data."""
    db_path = str(tmp_path / "test.sqlite")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Create species table (minimal schema)
    c.execute("""
        CREATE TABLE species (
            id TEXT PRIMARY KEY,
            latin_name TEXT,
            common_name TEXT,
            family TEXT,
            description TEXT,
            image TEXT,
            genome_assembly TEXT,
            sample_count INTEGER,
            has_phenotype INTEGER,
            has_genome INTEGER,
            genome_fa TEXT
        )
    """)

    # Insert test species
    c.execute(
        "INSERT INTO species (id, latin_name, common_name) VALUES (?, ?, ?)",
        ("Ginkgo_biloba", "Ginkgo biloba", "Ginkgo"),
    )
    c.execute(
        "INSERT INTO species (id, latin_name, common_name) VALUES (?, ?, ?)",
        ("cotton", "Gossypium hirsutum", "Cotton"),
    )

    # Create geo_samples table (same as import_geo.py would)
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

    # Insert sample geo data for Ginkgo biloba
    geo_rows = [
        ("Ginkgo biloba", "sample_gb_1", 35.6762, 139.6503, "Japan", 40.0, 15.5, 1500.0),
        ("Ginkgo biloba", "sample_gb_2", 32.06, 118.79, "China", 20.0, 16.2, 1100.0),
        ("Ginkgo biloba", "sample_gb_3", 39.9, 116.4, "China", 50.0, 12.8, 580.0),
        ("Ginkgo biloba", "sample_gb_4", 36.5, 127.0, "South Korea", 30.0, 13.1, 1300.0),
    ]
    c.executemany(
        "INSERT INTO geo_samples (species_latin, sample_name, latitude, longitude, country, elevation, bio1, bio12) VALUES (?,?,?,?,?,?,?,?)",
        geo_rows,
    )

    conn.commit()
    conn.close()

    return db_path


@pytest.fixture()
def client(test_db, tmp_path, monkeypatch):
    # Importing the app initializes both databases.
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(pipeline_db, "PIPELINE_DB_PATH", str(tmp_path / "pipeline.db"))
    from main import app

    with TestClient(app) as test_client:
        yield test_client


# ──────────────────────────────────────────────
# Test: API endpoint behaviors
# ──────────────────────────────────────────────

class TestGeoEndpoint:
    """Tests for GET /api/geo/{species_id}"""

    def test_geo_returns_samples_with_stats(self, client):
        """Species with geo data returns samples array and computed stats."""
        resp = client.get("/api/geo/Ginkgo_biloba")
        assert resp.status_code == 200
        data = resp.json()

        assert data["species_id"] == "Ginkgo_biloba"
        assert data["latin_name"] == "Ginkgo biloba"
        assert len(data["samples"]) == 4

        # Verify a sample has expected fields
        sample = data["samples"][0]
        assert "sample_name" in sample
        assert "latitude" in sample
        assert "longitude" in sample
        assert "country" in sample
        assert "elevation" in sample
        assert "bio1" in sample
        assert "bio12" in sample

        # Verify stats
        stats = data["stats"]
        assert stats is not None
        assert stats["total"] == 4
        assert stats["country_count"] == 3  # Japan, China, South Korea
        assert stats["lat_min"] == pytest.approx(32.06)
        assert stats["lat_max"] == pytest.approx(39.9)
        assert stats["elev_min"] == pytest.approx(20.0)
        assert stats["elev_max"] == pytest.approx(50.0)

    def test_geo_returns_empty_for_species_without_geo(self, client):
        """Species that exists but has no geo data returns empty samples + null stats."""
        resp = client.get("/api/geo/cotton")
        assert resp.status_code == 200
        data = resp.json()

        assert data["species_id"] == "cotton"
        assert data["latin_name"] == "Gossypium hirsutum"
        assert data["samples"] == []
        assert data["stats"] is None

    def test_geo_returns_404_for_nonexistent_species(self, client):
        """Non-existent species returns 404."""
        resp = client.get("/api/geo/nonexistent_species")
        assert resp.status_code == 404


# ──────────────────────────────────────────────
# Test: Import script creates correct table
# ──────────────────────────────────────────────

class TestImportScript:
    """Tests for import_geo.py table creation and data insertion."""

    def test_import_creates_table(self, tmp_path, monkeypatch):
        """The import script should create the geo_samples table with correct schema."""
        db_path = str(tmp_path / "import_test.sqlite")

        # Create minimal species table
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("""
            CREATE TABLE species (
                id TEXT PRIMARY KEY,
                latin_name TEXT,
                common_name TEXT,
                family TEXT,
                description TEXT,
                image TEXT,
                genome_assembly TEXT,
                sample_count INTEGER,
                has_phenotype INTEGER,
                has_genome INTEGER,
                genome_fa TEXT
            )
        """)
        conn.commit()
        conn.close()

        # Reproduce the source spreadsheet layout, including its two header rows.
        excel_path = tmp_path / "geo.xlsx"
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = import_geo.SHEET_NAME
        sheet.append(["Geographic sample data"])
        sheet.append([None] * 3 + ["Species", "Sample", "Latitude", "Longitude"])
        valid = [None] * 3 + ["Ginkgo biloba", "gb1", 32.06, 118.79, None, "China", 20, 16.2]
        sheet.append(valid + [None] * 10 + [1100])
        sheet.append([None] * 3 + ["Ginkgo biloba", "gb2", "NA", 118.79])
        workbook.save(excel_path)
        workbook.close()

        monkeypatch.setattr(import_geo, "DB_PATH", db_path)
        monkeypatch.setattr(import_geo, "EXCEL_PATH", excel_path)
        import_geo.main()

        # Verify table was created
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()

        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='geo_samples'")
        assert c.fetchone() is not None, "geo_samples table should be created"

        c.execute("SELECT COUNT(*) as cnt FROM geo_samples")
        count = c.fetchone()["cnt"]
        assert count == 1

        # Check index exists
        c.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_geo_species'")
        assert c.fetchone() is not None, "idx_geo_species index should be created"

        # Spot-check a row
        c.execute("SELECT * FROM geo_samples LIMIT 1")
        row = dict(c.fetchone())
        assert "species_latin" in row
        assert "sample_name" in row
        assert "latitude" in row
        assert "longitude" in row
        assert "country" in row
        assert "elevation" in row
        assert "bio1" in row
        assert "bio12" in row
        assert row["sample_name"] == "gb1"
        assert row["bio12"] == 1100

        conn.close()

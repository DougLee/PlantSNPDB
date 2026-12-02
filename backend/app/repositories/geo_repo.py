"""Geographic sample repository."""


def get_latin_name(conn, species_id: str):
    return conn.execute(
        "SELECT id, latin_name FROM species WHERE id = ?", (species_id,)
    ).fetchone()


def get_geo_samples_by_latin(conn, latin_name: str) -> list[dict]:
    normalized = latin_name.replace("_", " ").lower()
    cur = conn.execute(
        "SELECT sample_name, latitude, longitude, country, elevation, bio1, bio12 "
        "FROM geo_samples WHERE LOWER(REPLACE(species_latin, '_', ' ')) = ?",
        (normalized,),
    )
    return [dict(r) for r in cur.fetchall()]

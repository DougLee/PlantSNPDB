"""Phenotype repository."""


def get_traits_stats(conn, species_id: str) -> list[dict]:
    cur = conn.execute(
        "SELECT trait_key, COUNT(*) as count, MIN(trait_value) as min_val, "
        "MAX(trait_value) as max_val, AVG(trait_value) as avg_val "
        "FROM phenotypes WHERE species_id = ? GROUP BY trait_key",
        (species_id,),
    )
    return [dict(r) for r in cur.fetchall()]


def get_raw(conn, species_id: str, trait_key: str) -> list[dict]:
    cur = conn.execute(
        "SELECT sample_id, trait_value FROM phenotypes "
        "WHERE species_id = ? AND trait_key = ?",
        (species_id, trait_key),
    )
    return [dict(r) for r in cur.fetchall()]

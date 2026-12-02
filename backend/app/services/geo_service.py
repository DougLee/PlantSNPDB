"""Geo stats aggregation (extracted for testability)."""


def aggregate_stats(samples: list[dict]) -> dict | None:
    if not samples:
        return None
    lats = [s["latitude"] for s in samples if s["latitude"] is not None]
    elevs = [s["elevation"] for s in samples if s["elevation"] is not None]
    countries = set(s["country"] for s in samples if s["country"])
    return {
        "total": len(samples),
        "country_count": len(countries),
        "lat_min": min(lats) if lats else None,
        "lat_max": max(lats) if lats else None,
        "elev_min": min(elevs) if elevs else None,
        "elev_max": max(elevs) if elevs else None,
    }

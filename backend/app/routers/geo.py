"""Geographic data endpoint."""
from fastapi import APIRouter, Depends, HTTPException
from ..db import get_db
from ..repositories import geo_repo
from ..services import geo_service

router = APIRouter(prefix="/api/geo", tags=["geo"])


@router.get("/{species_id}")
def get_geo_data(species_id: str, conn=Depends(get_db)):
    species_row = geo_repo.get_latin_name(conn, species_id)
    if not species_row:
        raise HTTPException(status_code=404, detail=f"Species '{species_id}' not found")
    samples = geo_repo.get_geo_samples_by_latin(conn, species_row["latin_name"])
    return {
        "species_id": species_id,
        "latin_name": species_row["latin_name"],
        "samples": samples,
        "stats": geo_service.aggregate_stats(samples),
    }

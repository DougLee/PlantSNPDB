"""Phenotype endpoints.

Note: /stats and /traits both return the same aggregated stats (kept for
backward compat with the old main.py which shared one handler)."""
from fastapi import APIRouter, Depends
from ..db import get_db
from ..repositories import phenotype_repo

router = APIRouter(prefix="/api/phenotypes", tags=["phenotype"])


@router.get("/stats/{species_id}")
@router.get("/traits/{species_id}")
def get_traits(species_id: str, conn=Depends(get_db)):
    return phenotype_repo.get_traits_stats(conn, species_id)


@router.get("/raw/{species_id}/{trait_key}")
def get_raw(species_id: str, trait_key: str, conn=Depends(get_db)):
    return phenotype_repo.get_raw(conn, species_id, trait_key)

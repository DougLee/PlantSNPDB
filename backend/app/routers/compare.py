"""Cross-species comparison endpoints (MK/MKA test results)."""
from fastapi import APIRouter
from ..services import compare_service

router = APIRouter(prefix="/api/compare", tags=["compare"])


@router.get("/available")
def available(species: str, gene: str):
    return compare_service.available(species, gene)


@router.get("/results")
def results(species_a: str, species_b: str, gene_a: str):
    return compare_service.results(species_a, species_b, gene_a)

"""Species endpoints."""
from fastapi import APIRouter, Depends
from ..db import get_db
from ..repositories import species_repo

router = APIRouter(prefix="/api", tags=["species"])


@router.get("/species")
def list_species(conn=Depends(get_db)):
    return species_repo.list_all(conn)

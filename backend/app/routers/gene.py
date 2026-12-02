"""Gene sequence endpoints (protein / CDS). Read from FASTA files (slice #14)."""
from fastapi import APIRouter, HTTPException
from ..repositories import gene_repo

router = APIRouter(prefix="/api/gene", tags=["gene"])


@router.get("/protein/{species_id}/{gene_id}")
def get_protein(species_id: str, gene_id: str):
    row = gene_repo.get_protein(species_id, gene_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Protein sequence for {gene_id} not found")
    return {"gene_id": gene_id, "sequence": row["sequence"]}


@router.get("/cds/{species_id}/{gene_id}")
def get_cds(species_id: str, gene_id: str):
    row = gene_repo.get_cds(species_id, gene_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"CDS sequence for {gene_id} not found")
    return {"gene_id": gene_id, "sequence": row["sequence"]}

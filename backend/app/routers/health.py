"""Health check endpoint."""
import shutil
from fastapi import APIRouter, Depends
from ..db import get_db

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health(conn=Depends(get_db)):
    db_ok = True
    try:
        conn.execute("SELECT 1").fetchone()
    except Exception:
        db_ok = False
    bcftools_ok = shutil.which("bcftools") is not None
    return {"db": "ok" if db_ok else "error", "bcftools": bcftools_ok}

"""FastAPI app assembly. Replaces the 614-line main.py with a thin wiring layer.

All endpoints migrated (slice #13):
- species / health
- snp (search + genotypes + geo-genotypes)
- gene (protein / cds)
- geo (geo_data)
- phenotypes (stats / traits / raw)
- compare (available / results)
"""
import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from .infra.logging import setup_logging
from .infra.exceptions import register_exception_handlers
from .db import init_db
from .tasks.pipeline_db import init_pipeline_db
from .routers import species, health, snp, gene, geo, phenotype, compare, pipeline, auth, ortholog, alignment, diversity, mktest
from .config import DATA_DIR

setup_logging()
init_db()
init_pipeline_db()

app = FastAPI(title="plantSNPDB API")

# No CORS middleware: frontend is same-origin (nginx in front of us).
if os.path.isdir(DATA_DIR):
    app.mount("/data", StaticFiles(directory=DATA_DIR), name="data")

register_exception_handlers(app)

app.include_router(species.router)
app.include_router(health.router)
app.include_router(snp.router)
app.include_router(gene.router)
app.include_router(geo.router)
app.include_router(phenotype.router)
app.include_router(compare.router)
app.include_router(auth.router)
app.include_router(pipeline.router)
app.include_router(ortholog.router)
app.include_router(alignment.router)
app.include_router(diversity.router)
app.include_router(mktest.router)

"""Entry point shim. Keeps `uvicorn main:app` (Dockerfile) working while the
real app lives in app/main.py. Slice #13 — all endpoints migrated to app/."""
from app.main import app  # noqa: F401

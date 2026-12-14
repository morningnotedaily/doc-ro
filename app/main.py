"""FastAPI entry point serving both REST API and the Đọc Rõ web application."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.config import settings
from app.db.seed import seed_if_empty

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.seed_demo_data:
        seed_if_empty()
    yield


app = FastAPI(
    title="Đọc Rõ — Vietnamese Primary Reading Risk Screener",
    description=(
        "Auditable oral reading fluency & Vietnamese phonological error screening platform "
        "with regional dialect neutralization (South/North/Central) and append-only teacher audit logs."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/report/{token}", include_in_schema=False)
def serve_parent_report_page(token: str) -> FileResponse:  # noqa: ARG001
    return FileResponse(str(STATIC_DIR / "index.html"))

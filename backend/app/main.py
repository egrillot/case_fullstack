"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import artifacts, conversations, csv_files
from app.core.config import get_settings
from app.services import storage

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure the S3 bucket exists on startup (idempotent).
    try:
        storage.ensure_bucket()
    except Exception as exc:  # pragma: no cover - startup best effort
        print(f"[startup] could not ensure S3 bucket: {exc}")
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(csv_files.router, prefix="/api")
app.include_router(conversations.router, prefix="/api")
app.include_router(artifacts.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok"}

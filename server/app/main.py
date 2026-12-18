from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.auth_routes import router as auth_router
from app.config import settings
from app.api.routes import router as api_router
from app.services.auth import ensure_auth_indexes


@asynccontextmanager
async def lifespan(_: FastAPI):
    await ensure_auth_indexes()
    yield

app = FastAPI(
    title="PDF RAG API",
    description="API for ingesting PDF documents and querying them using RAG.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.CORS_ORIGINS.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(api_router, prefix="/api/v1")


@app.get("/", tags=["Health"])
async def health_check():
    return {"status": "ok", "message": "PDF RAG API is running"}

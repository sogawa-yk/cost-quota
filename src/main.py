"""FastAPI application entry point for the CQ Agent."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import agent_card, health, tasks
from src.config import get_settings
from src.observability import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: runs setup on startup."""
    setup_logging()
    yield


settings = get_settings()

app = FastAPI(
    title="CQ Agent",
    version=settings.app_version,
    lifespan=lifespan,
)

# CORS — allow all origins for PoC
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(agent_card.router)
app.include_router(tasks.router)

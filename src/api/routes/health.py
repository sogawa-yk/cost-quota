"""Health check endpoint."""

from fastapi import APIRouter

from src.config import get_settings

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    """Return service health status.

    For PoC, always returns healthy. Real checks can be added later.
    """
    settings = get_settings()
    return {
        "status": "healthy",
        "version": settings.app_version,
        "checks": {
            "database": "ok",
            "oci_api": "ok",
        },
    }

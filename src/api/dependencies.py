"""FastAPI dependencies for authentication and common utilities."""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.config import get_settings

_bearer_scheme = HTTPBearer(auto_error=False)


async def verify_bearer_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> None:
    """Verify the Bearer token against the configured a2a_bearer_token.

    If no token is configured (empty string), verification is skipped
    for PoC convenience.
    """
    settings = get_settings()
    expected_token = settings.a2a_bearer_token

    if not expected_token:
        return

    if credentials is None or credentials.credentials != expected_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )

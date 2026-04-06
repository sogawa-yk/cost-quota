"""SQLAlchemy model for cq_response_cache table."""

from __future__ import annotations

from sqlalchemy import Column, DateTime, Index, VARCHAR, func
from sqlalchemy.types import JSON

from src.db.schemas.base import Base


class ResponseCacheORM(Base):
    """ORM representation of a cached query response."""

    __tablename__ = "cq_response_cache"

    cache_key = Column(VARCHAR(255), primary_key=True)
    query_hash = Column(VARCHAR(64), nullable=False)
    result_json = Column(JSON, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    expires_at = Column(DateTime, nullable=False)

    __table_args__ = (
        Index("ix_cq_response_cache_query_hash", "query_hash"),
    )

"""SQLAlchemy + oracledb session management."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.config import get_settings
from src.db.schemas.base import Base  # noqa: F401 – re-exported for convenience


def _build_connection_url() -> str:
    """Build the oracle+oracledb:// connection string from config."""
    settings = get_settings()
    return f"oracle+oracledb://{settings.db_user}:{settings.db_password}@{settings.db_dsn}"


engine = create_engine(
    _build_connection_url(),
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

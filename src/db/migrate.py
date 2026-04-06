"""Migration script that creates all CQ schema tables."""

from __future__ import annotations

from src.db.session import engine
from src.db.schemas.base import Base

# Import all schemas so they register with Base.metadata
from src.db.schemas import cost_snapshot  # noqa: F401
from src.db.schemas import cost_metric  # noqa: F401
from src.db.schemas import limit_snapshot  # noqa: F401
from src.db.schemas import limit_metric  # noqa: F401
from src.db.schemas import issue_header  # noqa: F401
from src.db.schemas import issue_detail  # noqa: F401
from src.db.schemas import issue_resource  # noqa: F401
from src.db.schemas import issue_owner  # noqa: F401
from src.db.schemas import evaluation_run  # noqa: F401
from src.db.schemas import response_cache  # noqa: F401


def migrate() -> None:
    """Create all tables defined in the schema."""
    Base.metadata.create_all(bind=engine)
    print("All CQ schema tables created successfully.")


if __name__ == "__main__":
    migrate()

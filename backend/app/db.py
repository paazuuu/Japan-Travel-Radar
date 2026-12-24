from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


def _normalized_url(url: str) -> str:
    """Ensure SQLAlchemy uses the psycopg (v3) driver."""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def make_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        _normalized_url(settings.database_url),
        pool_pre_ping=True,
        # Sync endpoints run in a ~40-thread pool; the default 5+10 connections
        # would make them queue. Postgres allows 100 by default.
        pool_size=10,
        max_overflow=20,
        pool_recycle=1800,
        future=True,
    )


engine: Engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

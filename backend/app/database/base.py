"""SQLAlchemy engine, session and declarative base.

Uses PostgreSQL in production; falls back to an isolated in-memory SQLite for
tests so they never inherit stale rows from a previous run.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.app.core.config import get_settings

_settings = get_settings()


def _build_engine():
    url = _settings.database_url
    if os.environ.get("APP_ENV") == "test" or os.environ.get("USE_SQLITE") == "1":
        from sqlalchemy.pool import StaticPool
        return create_engine("sqlite://", connect_args={"check_same_thread": False},
                             poolclass=StaticPool)
    try:
        eng = create_engine(url, pool_pre_ping=True)
        return eng
    except Exception:
        url = "sqlite:///./pv_faults_dev.db"
        return create_engine(url, connect_args={"check_same_thread": False})


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from backend.app.models import db as models  # noqa
    Base.metadata.create_all(bind=engine)

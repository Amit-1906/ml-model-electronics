"""SQLAlchemy engine, session and declarative base.

Production uses PostgreSQL (set DATABASE_URL). When no real Postgres is
configured (e.g. a fresh deployment before external DB wiring, or local dev),
the engine falls back to a local SQLite file in a writable temp directory so
the API remains operational.
"""

from __future__ import annotations

import logging
import os
import tempfile

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.app.core.config import get_settings

logger = logging.getLogger("pv-platform.db")
_settings = get_settings()

_DB_BACKEND = "sqlite"


def _normalize_postgres_url(url: str) -> str:
    """Ensure SQLAlchemy uses psycopg v3 driver for PostgreSQL URLs."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _is_postgres_configured(url: str) -> bool:
    """A Postgres URL is considered configured only if it is not the placeholder."""
    if not url or not (url.startswith("postgresql") or url.startswith("postgres://")):
        return False
    if "changeme" in url and "localhost" in url:
        return False
    return True


def _sqlite_fallback_engine():
    """SQLite fallback in a writable temp dir (serverless-safe)."""
    sqlite_path = os.path.join(tempfile.gettempdir(), "pv_faults_dev.db")
    return create_engine(f"sqlite:///{sqlite_path}", connect_args={"check_same_thread": False})


def _build_engine():
    global _DB_BACKEND
    url = _settings.database_url
    if os.environ.get("APP_ENV") == "test" or os.environ.get("USE_SQLITE") == "1":
        from sqlalchemy.pool import StaticPool

        _DB_BACKEND = "sqlite_memory"
        return create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    if _is_postgres_configured(url):
        norm = _normalize_postgres_url(url)
        try:
            eng = create_engine(
                norm,
                pool_pre_ping=True,
                pool_recycle=300,
                pool_size=5,
                max_overflow=10,
            )
            _DB_BACKEND = "postgresql"
            return eng
        except Exception as e:
            logger.exception("Postgres engine creation failed (%s); using SQLite fallback.", e)
    _DB_BACKEND = "sqlite_tmp"
    return _sqlite_fallback_engine()


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def get_db_backend_info() -> dict:
    return {
        "backend": _DB_BACKEND,
        "persistent": _DB_BACKEND == "postgresql",
    }


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables (dev/test bootstrapping; use Alembic for prod migrations)."""
    try:
        from backend.app.models import db as models  # noqa: F401
        Base.metadata.create_all(bind=engine)
    except Exception as e:
        logger.exception("init_db failed: %s", e)


def seed_demo_user() -> None:
    """Idempotently create the documented demo user (engineer1 / Password123)."""
    try:
        from backend.app.core.security import hash_password
        from backend.app.models.db import User

        db = SessionLocal()
        try:
            if not db.query(User).filter(User.username == "engineer1").first():
                db.add(User(
                    username="engineer1",
                    email="engineer1@pv.io",
                    hashed_password=hash_password("Password123"),
                    role="engineer",
                ))
                db.commit()
        finally:
            db.close()
    except Exception as e:
        logger.exception("seed_demo_user failed: %s", e)

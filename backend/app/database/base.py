"""SQLAlchemy engine, session and declarative base.

Production uses PostgreSQL (set DATABASE_URL). When no real Postgres is
configured (e.g. a fresh Vercel deployment before external DB wiring, or local
dev), the engine falls back to a local SQLite file so the API remains
functional. On serverless platforms the SQLite fallback is non-persistent
across invocations — set DATABASE_URL to an external PostgreSQL for persistence.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.app.core.config import get_settings

_settings = get_settings()


def _is_postgres_configured(url: str) -> bool:
    """A Postgres URL is considered configured only if it is not the placeholder."""
    if not url or not url.startswith("postgresql"):
        return False
    # the default placeholder ships with "changeme" + "localhost"
    if "changeme" in url and "localhost" in url:
        return False
    return True


def _build_engine():
    url = _settings.database_url
    # Tests use an isolated in-memory SQLite so they never inherit stale rows.
    if os.environ.get("APP_ENV") == "test" or os.environ.get("USE_SQLITE") == "1":
        from sqlalchemy.pool import StaticPool
        return create_engine("sqlite://", connect_args={"check_same_thread": False},
                             poolclass=StaticPool)
    if _is_postgres_configured(url):
        try:
            return create_engine(url, pool_pre_ping=True)
        except Exception:
            pass
    # Fallback: local SQLite file (non-persistent on serverless platforms).
    return create_engine("sqlite:///./pv_faults_dev.db", connect_args={"check_same_thread": False})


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
    """Create all tables (dev/test bootstrapping; use Alembic for prod migrations).

    Wrapped so a transient DB connectivity issue at cold start never crashes the
    API — endpoints that touch the DB will surface the error per-request instead.
    """
    try:
        from backend.app.models import db as models  # noqa: F401  (register models)
        Base.metadata.create_all(bind=engine)
    except Exception:
        pass


def seed_demo_user() -> None:
    """Idempotently create the documented demo user (engineer1 / Password123).

    Runs at startup so the credentials shown in the login UI actually work on a
    fresh database. Safe to call on every cold start: it only inserts when the
    user is missing. On serverless platforms without an external DB the seed is
    non-persistent; with a real DATABASE_URL it persists.
    """
    try:
        from backend.app.models.db import User
        from backend.app.core.security import hash_password
        db = SessionLocal()
        try:
            if not db.query(User).filter(User.username == "engineer1").first():
                db.add(User(
                    username="engineer1", email="engineer1@pv.io",
                    hashed_password=hash_password("Password123"), role="engineer",
                ))
                db.commit()
        finally:
            db.close()
    except Exception:
        pass

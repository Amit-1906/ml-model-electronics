"""SQLAlchemy engine, session and declarative base.

Production uses PostgreSQL (set DATABASE_URL). When no real Postgres is
configured (e.g. a fresh Vercel deployment before external DB wiring, or local
dev), the engine falls back to a local SQLite file so the API remains
functional.

IMPORTANT: the SQLite fallback is written to a writable temp directory
(tempfile.gettempdir(), i.e. /tmp on Vercel/AWS Lambda). On serverless platforms
the function's deployment working directory is READ-ONLY, so a relative path
like ``sqlite:///./pv_faults_dev.db`` raises ``OperationalError: unable to open
database file`` at table-creation time. That error was silently swallowed by
init_db, leaving the ``users`` table missing -> every auth query returned HTTP
500 ("Login failed: server error"). Using /tmp fixes it.

For persistence across invocations on serverless platforms, set DATABASE_URL to
an external PostgreSQL (Neon / Supabase / Railway).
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


def _is_postgres_configured(url: str) -> bool:
    """A Postgres URL is considered configured only if it is not the placeholder."""
    if not url or not url.startswith("postgresql"):
        return False
    # the default placeholder ships with "changeme" + "localhost"
    if "changeme" in url and "localhost" in url:
        return False
    return True


def _sqlite_fallback_engine():
    """SQLite fallback in a writable temp dir (serverless-safe)."""
    sqlite_path = os.path.join(tempfile.gettempdir(), "pv_faults_dev.db")
    return create_engine(f"sqlite:///{sqlite_path}", connect_args={"check_same_thread": False})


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
            logger.warning("Postgres engine creation failed; using SQLite fallback.")
    return _sqlite_fallback_engine()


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
    API. The failure is logged (not silently swallowed) so misconfiguration is
    visible in platform logs.
    """
    try:
        from backend.app.models import db as models  # noqa: F401  (register models)
        Base.metadata.create_all(bind=engine)
    except Exception as e:
        logger.warning("init_db failed: %s", e)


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
    except Exception as e:
        logger.warning("seed_demo_user failed: %s", e)

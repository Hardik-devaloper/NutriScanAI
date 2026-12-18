from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import (
    is_local_database_host,
    is_supabase_pooler_url,
    normalize_database_url,
    settings,
)


def build_engine_kwargs(database_url: str, *, for_migrations: bool = False) -> Dict[str, Any]:
    """Build SQLAlchemy engine kwargs compatible with SQLite, local PostgreSQL, and Supabase/Render."""
    normalized = normalize_database_url(database_url)
    kwargs: Dict[str, Any] = {"pool_pre_ping": True}

    if normalized.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        return kwargs

    parsed = urlparse(normalized)
    query_params = parse_qs(parsed.query)
    connect_args: Dict[str, Any] = {
        "connect_timeout": settings.db_connect_timeout_seconds,
    }

    # Enforce SSL for non-local PostgreSQL hosts (e.g., Supabase, Render) unless sslmode is already set.
    ssl_required = settings.db_ssl_require
    if ssl_required is None:
        ssl_required = settings.is_production or not is_local_database_host(normalized)
    if ssl_required and "sslmode" not in query_params:
        connect_args["sslmode"] = "require"

    # PgBouncer / Supabase transaction pooler (port 6543) does not support server-side prepared statements.
    if settings.db_disable_prepared_statements or is_supabase_pooler_url(normalized):
        connect_args["prepare_threshold"] = None

    kwargs["connect_args"] = connect_args
    if not for_migrations:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
        kwargs["pool_recycle"] = settings.db_pool_recycle_seconds

    return kwargs


def build_engine(database_url: Optional[str] = None) -> Engine:
    target_url = normalize_database_url(database_url or settings.database_url)
    return create_engine(target_url, **build_engine_kwargs(target_url))


engine = build_engine()


SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(db: Optional[Session] = None) -> Tuple[bool, Optional[str]]:
    """
    Verify active database connectivity with `SELECT 1`.
    Never exposes credentials or raw DSNs in the returned error summary.
    """
    owns_session = db is None
    session = db or SessionLocal()
    try:
        session.execute(text("SELECT 1"))
        return True, None
    except Exception as exc:
        return False, type(exc).__name__
    finally:
        if owns_session:
            session.close()
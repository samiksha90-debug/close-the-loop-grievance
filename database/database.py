"""SQLAlchemy 2.x engine, session lifecycle, actor context, and health check."""

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import Engine, MetaData, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config.config import Settings, get_settings

NAMING_CONVENTION: dict[str, str] = {
    "ix": "idx_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "chk_%(table_name)s_%(constraint_name)s",
    "fk": "%(table_name)s_%(column_0_N_name)s_fkey",
    "pk": "%(table_name)s_pkey",
}


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base with consistent constraint naming."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


@dataclass(frozen=True, slots=True)
class ActorContext:
    """Authenticated actor identity propagated to PostgreSQL transaction-local GUCs."""

    actor_type: Literal["CITIZEN", "STAFF", "SYSTEM"]
    actor_id: UUID | None = None
    role: str | None = None
    admin_type: str | None = None
    department_id: UUID | None = None


_engine_cache: dict[str, Engine] = {}
_session_factory_cache: dict[str, sessionmaker[Session]] = {}


def _resolve_database_url(settings: Settings, *, use_test: bool = False) -> str:
    secret = settings.test_database_url if use_test else settings.database_url
    if secret is None:
        env_key = "TEST_DATABASE_URL" if use_test else "DATABASE_URL"
        raise RuntimeError(f"{env_key} is not configured in environment or .env")
    return secret.get_secret_value()


def create_db_engine(database_url: str, settings: Settings | None = None) -> Engine:
    """Create a configured SQLAlchemy Engine for PostgreSQL."""
    cfg = settings or get_settings()
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=cfg.db_pool_size,
        max_overflow=cfg.db_max_overflow,
        pool_timeout=cfg.db_pool_timeout,
        echo=cfg.db_echo,
    )


def get_engine(settings: Settings | None = None, *, use_test: bool = False) -> Engine:
    """Return cached SQLAlchemy Engine for the configured database."""
    cfg = settings or get_settings()
    cache_key = "test" if use_test else "primary"
    if cache_key not in _engine_cache:
        url = _resolve_database_url(cfg, use_test=use_test)
        _engine_cache[cache_key] = create_db_engine(url, cfg)
    return _engine_cache[cache_key]


def get_session_factory(
    settings: Settings | None = None, *, use_test: bool = False
) -> sessionmaker[Session]:
    """Return cached sessionmaker bound to the configured Engine."""
    cache_key = "test" if use_test else "primary"
    if cache_key not in _session_factory_cache:
        engine = get_engine(settings, use_test=use_test)
        _session_factory_cache[cache_key] = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
            class_=Session,
        )
    return _session_factory_cache[cache_key]


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy Session."""
    session_factory = get_session_factory()
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def transaction_scope(session: Session) -> Generator[Session, None, None]:
    """Context manager wrapping operations in an atomic database transaction."""
    if session.in_transaction():
        yield session
        return
    with session.begin():
        yield session


def set_actor_context(session: Session, actor: ActorContext) -> None:
    """Set transaction-local PostgreSQL actor GUCs using parameterized set_config."""
    if actor.actor_type == "CITIZEN":
        if actor.actor_id is None:
            raise ValueError("CITIZEN actor context requires actor_id")
        session.execute(
            text(
                "SELECT "
                "set_config('app.actor_citizen_id', :cid, true), "
                "set_config('app.actor_staff_id', '', true), "
                "set_config('app.actor_system', 'false', true)"
            ),
            {"cid": str(actor.actor_id)},
        )
    elif actor.actor_type == "STAFF":
        if actor.actor_id is None:
            raise ValueError("STAFF actor context requires actor_id")
        session.execute(
            text(
                "SELECT "
                "set_config('app.actor_citizen_id', '', true), "
                "set_config('app.actor_staff_id', :sid, true), "
                "set_config('app.actor_system', 'false', true)"
            ),
            {"sid": str(actor.actor_id)},
        )
    elif actor.actor_type == "SYSTEM":
        session.execute(
            text(
                "SELECT "
                "set_config('app.actor_citizen_id', '', true), "
                "set_config('app.actor_staff_id', '', true), "
                "set_config('app.actor_system', 'true', true)"
            )
        )
    else:
        raise ValueError(f"Unsupported actor_type: {actor.actor_type}")


def check_database_health(
    settings: Settings | None = None, *, use_test: bool = False
) -> dict[str, str]:
    """Execute a read-only SELECT 1 health check without exposing connection details."""
    try:
        engine = get_engine(settings, use_test=use_test)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "reachable"}
    except (RuntimeError, SQLAlchemyError) as exc:
        return {"status": "unhealthy", "detail": type(exc).__name__}

"""Alembic environment configuration for Incursion."""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

import database.models  # noqa: F401 - register all ORM models on Base.metadata
from config.config import get_settings
from database.database import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_database_url() -> str:
    """Resolve database URL from ALEMBIC_DATABASE_URL override or application Settings."""
    override = os.getenv("ALEMBIC_DATABASE_URL")
    if override and override.strip():
        return override.strip()
    settings = get_settings()
    if settings.database_url is None:
        raise RuntimeError(
            "DATABASE_URL (or ALEMBIC_DATABASE_URL) must be set before running online migrations."
        )
    return settings.database_url.get_secret_value()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode without a live database connection."""
    url = os.getenv("ALEMBIC_DATABASE_URL") or "postgresql+psycopg://postgres@127.0.0.1:5432/incursion_dev"
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode with a live PostgreSQL connection."""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _get_database_url()

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

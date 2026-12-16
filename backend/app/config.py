"""Application settings, read from environment variables (never hardcoded credentials)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, replace
from pathlib import Path

try:  # Optional convenience for local development: load backend/.env if present.
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:  # pragma: no cover
    pass

_SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
DEFAULT_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


@dataclass(frozen=True)
class Settings:
    db_schema: str = "matchmaker"
    pg_host: str | None = None
    pg_port: int = 5432
    pg_database: str = "databricks_postgres"
    pg_user: str | None = None
    pg_password: str | None = None  # only for non-Lakebase Postgres (e.g. CI); Lakebase uses OAuth tokens
    pg_sslmode: str = "require"
    lakebase_instance_name: str | None = None
    dev_user_email: str | None = None
    running_on_databricks: bool = False
    run_migrations: bool = True
    static_dir: Path = DEFAULT_STATIC_DIR

    def __post_init__(self) -> None:
        if not _SCHEMA_RE.match(self.db_schema):
            raise ValueError(f"Invalid DB_SCHEMA {self.db_schema!r}: use lowercase letters, digits, underscore")

    @property
    def database_configured(self) -> bool:
        return bool(self.pg_host or self.lakebase_instance_name)

    @classmethod
    def from_env(cls, **overrides) -> "Settings":
        on_databricks = _env("DATABRICKS_APP_NAME") is not None
        settings = cls(
            db_schema=_env("DB_SCHEMA", "matchmaker"),
            pg_host=_env("PGHOST"),
            pg_port=int(_env("PGPORT", "5432")),
            pg_database=_env("PGDATABASE", "databricks_postgres"),
            pg_user=_env("PGUSER"),
            pg_password=_env("PGPASSWORD"),
            pg_sslmode=_env("PGSSLMODE", "require"),
            lakebase_instance_name=_env("LAKEBASE_INSTANCE_NAME"),
            # A dev identity must never be honoured in the deployed app.
            dev_user_email=None if on_databricks else _env("DEV_USER_EMAIL"),
            running_on_databricks=on_databricks,
            run_migrations=_env("RUN_MIGRATIONS", "true").lower() in {"1", "true", "yes"},
            static_dir=Path(_env("STATIC_DIR", str(DEFAULT_STATIC_DIR))),
        )
        return replace(settings, **overrides) if overrides else settings

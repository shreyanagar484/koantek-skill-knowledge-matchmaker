"""Lakebase (PostgreSQL) connectivity.

Lakebase authenticates Postgres connections with short-lived Databricks OAuth tokens
(~1 hour). We never store a password: every *new* pooled connection asks the
TokenProvider for a token, which is cached and refreshed well before expiry.

* Deployed (Databricks Apps): the app's database resource injects PGHOST/PGUSER/...; the
  token comes from the app service principal's credentials (WorkspaceClient auto-auth).
* Local: LAKEBASE_INSTANCE_NAME + your Databricks CLI login. Host and user are resolved
  through the Databricks SDK and the token via generate_database_credential.
"""
from __future__ import annotations

import logging
import os
import ssl
import threading
import time
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .migrate import run_migrations

if TYPE_CHECKING:  # pragma: no cover
    from databricks.sdk import WorkspaceClient

log = logging.getLogger(__name__)


class TokenProvider:
    """Returns a valid Postgres password (an OAuth token for Lakebase), cached for 40 minutes."""

    REFRESH_AFTER_SECONDS = 40 * 60

    def __init__(self, settings: Settings):
        self._settings = settings
        self._lock = threading.Lock()
        self._token: str | None = None
        self._fetched_at = 0.0
        self._client: "WorkspaceClient | None" = None

    def workspace(self) -> "WorkspaceClient":
        if self._client is None:
            from databricks.sdk import WorkspaceClient

            self._client = WorkspaceClient()
        return self._client

    def get(self) -> str:
        if self._settings.pg_password:
            return self._settings.pg_password
        with self._lock:
            fresh = self._token and (time.monotonic() - self._fetched_at) < self.REFRESH_AFTER_SECONDS
            if not fresh:
                self._token = self._mint()
                self._fetched_at = time.monotonic()
            return self._token  # type: ignore[return-value]

    def _mint(self) -> str:
        ws = self.workspace()
        if self._settings.lakebase_instance_name:
            cred = ws.database.generate_database_credential(
                request_id=str(uuid.uuid4()),
                instance_names=[self._settings.lakebase_instance_name],
            )
            log.info("Minted Lakebase credential for instance %s", self._settings.lakebase_instance_name)
            return cred.token
        # Inside Databricks Apps the service principal's OAuth token is accepted by Lakebase.
        return ws.config.oauth_token().access_token


def _resolve_host_and_user(settings: Settings, tokens: TokenProvider) -> tuple[str, str]:
    host, user = settings.pg_host, settings.pg_user
    if host and user:
        return host, user
    if not settings.lakebase_instance_name:
        raise RuntimeError("Database not configured: set PGHOST/PGUSER or LAKEBASE_INSTANCE_NAME")
    ws = tokens.workspace()
    if not host:
        instance = ws.database.get_database_instance(name=settings.lakebase_instance_name)
        host = instance.read_write_dns
        if not host:
            raise RuntimeError(f"Lakebase instance {settings.lakebase_instance_name!r} has no endpoint yet")
    if not user:
        user = ws.current_user.me().user_name
    return host, user  # type: ignore[return-value]


def select_driver() -> str:
    """psycopg (native libpq) by default; pure-Python pg8000 if psycopg cannot load or DB_DRIVER=pg8000."""
    forced = os.environ.get("DB_DRIVER", "").strip().lower()
    if forced in {"psycopg", "pg8000"}:
        return forced
    try:
        import psycopg  # noqa: F401
        return "psycopg"
    except ImportError as exc:
        log.warning("psycopg unavailable (%s); falling back to pg8000", str(exc).splitlines()[0])
        return "pg8000"


def _connect_args(driver: str, settings: Settings) -> dict:
    if driver == "pg8000":
        ssl_ctx = ssl.create_default_context() if settings.pg_sslmode != "disable" else None
        return {"ssl_context": ssl_ctx, "application_name": "koantek-matchmaker", "timeout": 15}
    return {"sslmode": settings.pg_sslmode, "application_name": "koantek-matchmaker", "connect_timeout": 15}


def create_db_engine(settings: Settings) -> Engine:
    tokens = TokenProvider(settings)
    host, user = _resolve_host_and_user(settings, tokens)
    driver = select_driver()
    url = URL.create(
        f"postgresql+{driver}",
        username=user,
        host=host,
        port=settings.pg_port,
        database=settings.pg_database,
    )
    engine = create_engine(
        url,
        connect_args=_connect_args(driver, settings),
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=30 * 60,  # recycle before the token used to open the connection matters
    )
    schema = settings.db_schema

    @event.listens_for(engine, "do_connect")
    def _inject_token(dialect, conn_rec, cargs, cparams):  # noqa: ANN001
        cparams["password"] = tokens.get()

    @event.listens_for(engine, "connect")
    def _set_search_path(dbapi_conn, conn_rec):  # noqa: ANN001
        cur = dbapi_conn.cursor()
        try:
            cur.execute(f'SET search_path TO "{schema}", public')
        finally:
            cur.close()
        dbapi_conn.commit()

    return engine


class Database:
    """Lazily initialises the engine (and runs migrations), retrying if the database is down.

    This keeps the app itself up (e.g. /canary, /api/health) while Lakebase is starting.
    """

    RETRY_SECONDS = 10.0

    def __init__(self, settings: Settings):
        self.settings = settings
        self.engine: Engine | None = None
        self.session_factory: sessionmaker[Session] | None = None
        self.last_error: str | None = None
        self._last_attempt: float | None = None
        self._lock = threading.Lock()

    def ensure(self) -> sessionmaker[Session] | None:
        if self.session_factory is not None:
            return self.session_factory
        with self._lock:
            if self.session_factory is not None:
                return self.session_factory
            now = time.monotonic()
            if self._last_attempt is not None and now - self._last_attempt < self.RETRY_SECONDS:
                return None
            self._last_attempt = now
            if not self.settings.database_configured:
                self.last_error = "Database is not configured (set LAKEBASE_INSTANCE_NAME or PGHOST)"
                return None
            engine = None
            try:
                engine = create_db_engine(self.settings)
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                if self.settings.run_migrations:
                    applied = run_migrations(engine, self.settings.db_schema)
                    if applied:
                        log.info("Applied migrations: %s", ", ".join(applied))
                self.engine = engine
                self.session_factory = sessionmaker(engine, expire_on_commit=False)
                self.last_error = None
                log.info("Connected to database (schema=%s)", self.settings.db_schema)
            except Exception as exc:  # noqa: BLE001 - we surface the failure via /api/health
                self.last_error = f"{type(exc).__name__}: {exc}"
                log.exception("Database initialisation failed")
                if engine is not None:
                    engine.dispose()
            return self.session_factory

    def ping(self) -> bool:
        if self.ensure() is None or self.engine is None:
            return False
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as exc:  # noqa: BLE001
            self.last_error = f"{type(exc).__name__}: {exc}"
            return False

    def dispose(self) -> None:
        if self.engine is not None:
            self.engine.dispose()

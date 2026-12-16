"""Test fixtures.

Unit tests need nothing. Integration tests (marked `integration`) run against the real
Lakebase instance configured in backend/.env, inside a throw-away schema (mm_test_<random>)
that is dropped afterwards - so they never touch dev or production data.
"""
from __future__ import annotations

import uuid
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def offline_client() -> TestClient:
    """App with no database configured - for endpoints that must work regardless."""
    settings = Settings(pg_host=None, lakebase_instance_name=None, static_dir=Path("__no_static__"))
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture(scope="session")
def db_client() -> TestClient:
    base = Settings.from_env()
    if not base.database_configured:
        pytest.skip("No database configured (set LAKEBASE_INSTANCE_NAME or PGHOST in backend/.env)")
    schema = f"mm_test_{uuid.uuid4().hex[:8]}"
    settings = replace(base, db_schema=schema, dev_user_email=None, static_dir=Path("__no_static__"))
    app = create_app(settings)
    with TestClient(app) as client:
        database = app.state.database
        if not database.ping():
            pytest.skip(f"Database unreachable: {database.last_error}")
        try:
            yield client
        finally:
            with database.engine.begin() as conn:
                conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


class User:
    """A signed-in consultant, simulated with the header the Databricks Apps proxy sends."""

    def __init__(self, client: TestClient, email: str):
        self.client = client
        self.email = email
        self.headers = {"X-Forwarded-Email": email}

    def get(self, url, **kw):
        return self.client.get(url, headers=self.headers, **kw)

    def post(self, url, **kw):
        return self.client.post(url, headers=self.headers, **kw)

    def put(self, url, **kw):
        return self.client.put(url, headers=self.headers, **kw)

    def patch(self, url, **kw):
        return self.client.patch(url, headers=self.headers, **kw)

    def delete(self, url, **kw):
        return self.client.delete(url, headers=self.headers, **kw)

    @property
    def id(self) -> str:
        return self.get("/api/me").json()["id"]


@pytest.fixture()
def make_user(db_client):
    run = uuid.uuid4().hex[:6]

    def _make(name: str) -> User:
        return User(db_client, f"{name}+{run}@example.com")

    return _make

"""FastAPI dependencies: database session and the signed-in consultant.

Authentication: Databricks Apps puts every app behind workspace SSO. After sign-in, the
Apps proxy forwards the user's identity in X-Forwarded-Email / X-Forwarded-Preferred-Username
headers, so the app never sees or stores passwords. Locally (no proxy) DEV_USER_EMAIL is used.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .db import Database
from .errors import ServiceUnavailableError, UnauthorizedError
from .models import Consultant

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+$")


@dataclass(frozen=True)
class Identity:
    email: str
    display_name: str


def get_database(request: Request) -> Database:
    return request.app.state.database


def get_db(database: Database = Depends(get_database)) -> Iterator[Session]:
    factory = database.ensure()
    if factory is None:
        raise ServiceUnavailableError(
            "The database is not reachable right now. Please try again shortly.",
            details=database.last_error if not database.settings.running_on_databricks else None,
        )
    session = factory()
    try:
        yield session
    finally:
        session.close()


def get_identity(request: Request) -> Identity:
    settings = request.app.state.settings
    email = request.headers.get("x-forwarded-email") or settings.dev_user_email
    if not email or not _EMAIL_RE.match(email.strip()):
        raise UnauthorizedError("No authenticated user. Open the app through Databricks Apps.")
    email = email.strip().lower()
    # X-Forwarded-User is a numeric user id on Databricks, so it is never used as a name.
    candidates = [request.headers.get("x-forwarded-preferred-username"), email]
    name = next((n for n in map(display_name_from, candidates) if n), email)
    return Identity(email=email, display_name=name[:120])


def display_name_from(value: str | None) -> str | None:
    """'jane.doe+work@x.com' -> 'Jane Doe'. Returns None for values without letters (e.g. numeric ids)."""
    if not value:
        return None
    local = value.split("@")[0].split("+")[0]  # drop domain and sub-addressing tag
    name = " ".join(local.replace(".", " ").replace("_", " ").replace("-", " ").split()).title()
    return name if any(ch.isalpha() for ch in name) else None


def get_current_consultant(
    db: Session = Depends(get_db), identity: Identity = Depends(get_identity)
) -> Consultant:
    from .services import consultants

    return consultants.get_or_create(db, identity)

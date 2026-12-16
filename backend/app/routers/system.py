from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, PlainTextResponse

from ..db import Database
from ..deps import get_database

router = APIRouter()

CANARY_TEXT = "A canary in the coal mine is an early warning sign of danger."


@router.get("/canary", response_class=PlainTextResponse, tags=["system"], summary="Canary check")
def canary() -> PlainTextResponse:
    return PlainTextResponse(CANARY_TEXT)


@router.get("/api/health", tags=["system"], summary="Liveness and database connectivity")
def health(database: Database = Depends(get_database)) -> JSONResponse:
    db_ok = database.ping()
    body = {
        "status": "ok" if db_ok else "degraded",
        "database": "ok" if db_ok else "unavailable",
        "schema": database.settings.db_schema,
    }
    if not db_ok and not database.settings.running_on_databricks:
        body["detail"] = database.last_error
    return JSONResponse(body, status_code=200 if db_ok else 503)

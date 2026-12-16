"""FastAPI application factory: API routes, /canary, error handling, and the React SPA."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .db import Database
from .errors import NotFoundError, register_error_handlers
from .routers import consultants, discovery, projects, requests, skills, system

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    database = Database(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Connect + migrate eagerly so the first user request is fast; failures are retried lazily.
        database.ensure()
        yield
        database.dispose()

    app = FastAPI(
        title="Koantek Skill & Knowledge Matchmaker",
        version="1.0.0",
        description="Register project context, share skills, discover peers and request knowledge-sharing sessions.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.database = database
    register_error_handlers(app)

    app.include_router(system.router)
    app.include_router(consultants.router)
    app.include_router(skills.router)
    app.include_router(projects.router)
    app.include_router(discovery.router)
    app.include_router(requests.router)

    _mount_frontend(app, settings)
    return app


def _mount_frontend(app: FastAPI, settings: Settings) -> None:
    static_dir = settings.static_dir
    index = static_dir / "index.html"
    if not index.exists():
        log.warning("Frontend build not found at %s - serving API only", static_dir)
        return
    if (static_dir / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise NotFoundError("API route not found")
        candidate = (static_dir / full_path).resolve()
        if full_path and candidate.is_file() and static_dir.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index)  # client-side routing


app = create_app()

"""Entrypoint used by Databricks Apps (and handy locally): `python run.py`."""
import os

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("DATABRICKS_APP_PORT", os.environ.get("PORT", "8000")))
    reload = os.environ.get("UVICORN_RELOAD", "").lower() in {"1", "true", "yes"}
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=reload, proxy_headers=True)

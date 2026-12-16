# Developer Guide

How to set up, run, test and deploy the Matchmaker. For the design itself see
[ARCHITECTURE.md](ARCHITECTURE.md).

All commands are PowerShell, run from the repository root unless stated otherwise.

---

## 1. Prerequisites

| Tool | Version | Check |
|---|---|---|
| Python | 3.12 | `py -3.12 --version` |
| Node.js + npm | 20+ | `node --version` |
| Databricks CLI | 0.250+ (bundles with `database_instances`) | `databricks --version` |
| Git | any | `git --version` |
| Databricks workspace | Free Edition is enough | - |

## 2. One-time setup

```powershell
git clone <repo-url> koantek-matchmaker
cd koantek-matchmaker
.\scripts\setup.ps1
```

`setup.ps1` creates the Python virtual environment in `.venv`, installs backend and test dependencies,
runs `npm install` in `frontend/`, and copies `backend/.env.example` to `backend/.env`.

Sign the Databricks CLI in to your workspace. This opens a browser; credentials are stored by the CLI, not
in this repo:

```powershell
databricks auth login --host https://<your-workspace>.cloud.databricks.com
```

## 3. Configuration

Settings come only from environment variables. Locally they're read from `backend/.env`, which is
git-ignored. **No secrets go in it.** The database password is a short-lived OAuth token minted from your
CLI login.

| Variable | Local value | Meaning |
|---|---|---|
| `DATABRICKS_CONFIG_PROFILE` | `DEFAULT` | CLI profile used to get Lakebase tokens |
| `LAKEBASE_INSTANCE_NAME` | `koantek-matchmaker-db` | Lakebase instance; host and Postgres user are looked up from it |
| `PGDATABASE` | `databricks_postgres` | Database name |
| `DB_SCHEMA` | `matchmaker_dev` | Postgres schema. Use a different one from the deployed app (`matchmaker`) |
| `DEV_USER_EMAIL` | your workspace email | Who you are locally. **Ignored on Databricks.** |
| `PGHOST`, `PGUSER`, `PGPORT`, `PGSSLMODE` | (unset) | Optional overrides. Injected automatically on Databricks Apps |
| `DB_DRIVER` | (unset) | Force `psycopg` or `pg8000` (auto-detected otherwise) |
| `RUN_MIGRATIONS` | `true` | Apply SQL migrations on startup |

On Databricks Apps, `backend/app.yaml` sets `DB_SCHEMA=matchmaker` and the app's database resource
injects the `PG*` variables.

> The Lakebase instance must exist before you can run locally with a database. Deploy once (section 6),
> or the app runs without one and `/api/health` reports `degraded`.

## 4. Running locally

```powershell
.\scripts\dev.ps1
```

* Backend: FastAPI with auto-reload on http://localhost:8000 (API docs at http://localhost:8000/docs).
* Frontend: Vite dev server on **http://localhost:5173**. It proxies `/api` and `/canary` to the backend.

On first start the backend creates the `DB_SCHEMA` schema and applies the migrations.

**Acting as another user.** In development builds, a yellow **DEV** bar at the top lets you type any
email and act as that person. Use it to test the request flow from both sides (send as one user, accept as
another). The bar doesn't exist in the production build, and the backend ignores `DEV_USER_EMAIL` on
Databricks.

**Demo data (optional).** Loads 5 demo consultants, 4 projects and 2 requests. Safe to run more than once:

```powershell
cd backend
..\.venv\Scripts\python.exe -m app.seed_demo
```

To seed the *deployed* app's schema instead, set `$env:DB_SCHEMA = "matchmaker"` first.

**Running the backend alone:**

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

If the UI has been built (`npm run build`), the backend also serves it on http://localhost:8000.

## 5. Tests

```powershell
.\scripts\test.ps1
```

This runs:

| Suite | What it covers | Needs DB? |
|---|---|---|
| `backend/tests/test_unit.py` | `/canary` exact text, offline behaviour, error envelope, scoring and ranking, request state machine, validation, migration parsing, identity handling | No |
| `backend/tests/test_api_integration.py` | Full API flows against real Lakebase in a throw-away `mm_test_*` schema (dropped afterwards): profiles, skills, project permissions, discovery ranking, request lifecycle and privacy | Yes (skipped if not configured) |
| `npm run typecheck` | TypeScript strict type-check | No |
| `npm test` (Vitest) | API client error handling, request card actions | No |

Run a subset:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests/test_unit.py      # fast, no database
..\.venv\Scripts\python.exe -m pytest -m integration           # Lakebase only
```

The integration tests make many round trips to Lakebase, so they take several minutes from a laptop.

## 6. Deploying to Databricks

```powershell
.\scripts\deploy.ps1                    # uses DATABRICKS_CONFIG_PROFILE or the default profile
.\scripts\deploy.ps1 -CliProfile myws   # a specific CLI profile
```

The script:

1. Builds the React app into `backend/static/`.
2. Runs `databricks bundle validate`.
3. Runs `databricks bundle deploy`. The first deploy creates the Lakebase instance, which takes several
   minutes.
4. Runs `databricks bundle run matchmaker_app` to start the app, and prints the app URL.

The bundle files:

| File | Declares |
|---|---|
| `databricks.yml` | Bundle name, variables (`app_name`, `db_instance_name`, `db_capacity`), what to sync, target `dev` |
| `resources/database.yml` | Lakebase instance `koantek-matchmaker-db` (`CU_1`) |
| `resources/app.yml` | The Databricks App, its source (`backend/`) and its Lakebase database resource |

Override a variable at deploy time, e.g. `databricks bundle deploy --var db_capacity=CU_2`.

**Check the deployment:**

```powershell
databricks apps get koantek-matchmaker          # status and URL
databricks apps logs koantek-matchmaker         # application logs
```

Then open `<app-url>/canary` and `<app-url>/api/health` in a browser where you're signed in to the
workspace.

**Removing everything:** `databricks bundle destroy` deletes the app **and the Lakebase instance with all
its data**.

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `/api/health` returns 503 `not configured` | `LAKEBASE_INSTANCE_NAME` / `PGHOST` not set; check `backend/.env` |
| `/api/health` returns 503 `degraded` | Lakebase unreachable or stopped. Check the instance in the workspace under **Compute → Database instances**; the app retries automatically |
| `default auth: cannot configure default credentials` | The Databricks CLI isn't logged in, or isn't on `PATH` in this terminal. Run `databricks auth login` and open a new terminal |
| `ImportError` / DLL blocked for psycopg on Windows | Windows Application Control blocked libpq. The app falls back to `pg8000` automatically; set `DB_DRIVER=pg8000` to force it |
| 401 `No authenticated user` locally | `DEV_USER_EMAIL` is empty in `backend/.env` |
| Port 8000 serves only the API (404 on `/`) | The UI hasn't been built; run `npm run build` in `frontend/`, or use the dev server on 5173 |
| Deploy fails on the database instance | Instance names are unique per workspace; change `db_instance_name` in `databricks.yml` |

## 8. Project conventions

* **Layering:** routers only translate HTTP; business rules live in `services/`; validation in
  `schemas.py`; database constraints back up every rule.
* **Schema changes:** add a new numbered file in `backend/app/migrations/` (e.g. `003_add_x.sql`). Never
  edit a migration that has been applied.
* **Errors:** raise the types in `app/errors.py` (`NotFoundError`, `ForbiddenError`, `ConflictError`, ...). They are
  turned into the standard JSON error envelope.
* **Credentials:** never put tokens, passwords or workspace URLs in code or committed files.

# Koantek Skill & Knowledge Matchmaker

An internal app that connects consultants working on isolated client engagements. Consultants list their
**skills** and **project context**, **discover colleagues** with the expertise they need, and send
**knowledge-sharing session** or **technical review** requests.

Built as a Databricks App backed by Lakebase (managed PostgreSQL), and deployed entirely as code with a
Declarative Automation Bundle.

| Layer | Technology |
|---|---|
| Frontend | React 18 + TypeScript (Vite), React Router |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2 |
| Database | Databricks **Lakebase** (managed PostgreSQL) |
| Hosting | **Databricks Apps** (Free Edition) |
| Deployment | Databricks CLI + **Declarative Automation Bundle** (`databricks.yml`) |

## Features

* **Sign-in with Databricks**: no extra passwords. A profile is created automatically on first visit.
* **Consultant profiles**: title, timezone, region, bio, and rated skills (level 1-5 plus years).
* **Projects**: register engagements with team members, roles and tech stack.
* **Skill discovery**: search one or more skills and get colleagues ranked by coverage and an explainable
  score, with the reasons shown (*"MLflow: Expert (5/5, 5 yrs) - used on Churn Prediction Platform"*).
* **Knowledge requests**: ask for a session or a review. Recipients accept or decline, and both sides
  track it to completion. Permissions are enforced on the server.
* **`GET /canary`**: returns the plain text `A canary in the coal mine is an early warning sign of danger.`

## Documentation

| Guide | For | Contents |
|---|---|---|
| [User Guide](docs/USER_GUIDE.md) | Consultants using the app | Profile, projects, discovery, requests, FAQ |
| [Developer Guide](docs/DEVELOPER_GUIDE.md) | Engineers | Setup, configuration, running locally, tests, deployment, troubleshooting |
| [Architecture](docs/ARCHITECTURE.md) | Engineers and reviewers | System design, data model (ER diagram), API design, UI components |

Interactive API documentation (OpenAPI) is served by the running app at **`/docs`**.

## Quick start

Requires Python 3.12, Node.js 20+, the Databricks CLI and a Databricks workspace.

```powershell
# 1. Install dependencies (Python venv + npm) and create backend\.env
.\scripts\setup.ps1

# 2. Sign the CLI in to your workspace (credentials stay with the CLI, never in this repo)
databricks auth login --host https://<your-workspace>.cloud.databricks.com

# 3. Deploy: builds the UI, creates the Lakebase instance and the app, starts it
.\scripts\deploy.ps1

# 4. Run locally against Lakebase: set DEV_USER_EMAIL in backend\.env, then
.\scripts\dev.ps1            # open http://localhost:5173

# 5. Run all tests
.\scripts\test.ps1
```

Details for each step are in the [Developer Guide](docs/DEVELOPER_GUIDE.md).

## Repository layout

```
koantek-matchmaker/
├── backend/                  FastAPI app (also the Databricks App source folder)
│   ├── app/                  routers/ → services/ → models.py, migrations/*.sql
│   ├── tests/                unit + Lakebase integration tests (pytest)
│   ├── app.yaml              Databricks Apps start command and environment
│   └── requirements*.txt
├── frontend/                 React + TypeScript UI (built into backend/static/)
├── resources/                Bundle resources: Lakebase instance, Databricks App
├── databricks.yml            Declarative Automation Bundle definition
├── scripts/                  setup / dev / test / deploy (PowerShell)
└── docs/                     User guide, developer guide, architecture
```

## Security

* No credentials are stored in code or configuration. Lakebase is accessed with short-lived OAuth tokens
  minted by the Databricks SDK (from your CLI login locally, or from the app's service principal when
  deployed).
* User identity comes from the Databricks Apps sign-in proxy. The local-only `DEV_USER_EMAIL` override
  is ignored when the app runs on Databricks.
* `backend/.env` and other local files are git-ignored and excluded from the bundle upload.

## Live Demo

- **Application URL:** https://koantek-matchmaker-7474656045433516.aws.databricksapps.com

Note: The application requires Databricks workspace authentication.

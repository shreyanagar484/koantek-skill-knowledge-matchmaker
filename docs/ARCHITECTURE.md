# Architecture & Design

This document explains how the Matchmaker is built: the system architecture, the data model, the API
design and the UI components. For how to *use* the app see the [User Guide](USER_GUIDE.md); for how to
*run, test and deploy* it see the [Developer Guide](DEVELOPER_GUIDE.md).

---

## 1. The idea in plain words

> Koantek consultants are spread across many client projects and time zones. Today, if you need an expert
> in, say, Unity Catalog, you ask around on chat and hope. The Matchmaker is an internal "who knows what"
> directory: everyone lists what they're good at and what project they're on. When you're stuck, you search
> for the skill, see a ranked list of colleagues **with the reasons they're a good match** (e.g. *"Expert,
> 6 years, used it on the Fabrikam migration"*), and send them a request for a short session or a review.
> They accept or decline, and both sides track it to completion.

Sign-in is the company's normal Databricks login - no extra passwords.

## 2. System architecture

```
 Browser ──(Databricks SSO)──▶ Databricks Apps proxy ──X-Forwarded-Email──▶ FastAPI app (uvicorn)
                                                                            ├─ /canary            plain-text probe
                                                                            ├─ /api/*             JSON API (OpenAPI at /docs)
                                                                            ├─ /*                 React SPA (built static files)
                                                                            └─ SQLAlchemy ──OAuth token──▶ Lakebase Postgres
```

* **One app, one origin.** FastAPI serves both the API and the built React files (no CORS, one deploy).
* **Authentication** is delegated to the platform. Databricks Apps only lets signed-in workspace users
  reach the app and forwards their identity in `X-Forwarded-Email`. The first request from a new user
  creates their consultant profile (just-in-time provisioning). Locally, `DEV_USER_EMAIL` stands in for
  the header; it is ignored when running on Databricks.
* **No stored credentials.** The app's Lakebase *database resource* injects `PGHOST/PGUSER/...`; the
  Postgres password is a short-lived OAuth token minted by the Databricks SDK for the app's service
  principal and refreshed automatically for every new pooled connection (`backend/app/db.py`).
* **Database driver.** psycopg 3 is used by default; the pure-Python `pg8000` driver is used
  automatically when psycopg's native library can't load (e.g. blocked by Windows Application Control).
  `DB_DRIVER=psycopg|pg8000` forces one.
* **Resilience.** If Lakebase is starting/unreachable the app still boots; `/api/health` reports
  `degraded` and connections are retried lazily.
* **Clean layering.** `routers/` (HTTP only) → `services/` (business rules, queries) → `models.py`
  (ORM) → Postgres. Request/response contracts live in `schemas.py`.

### Code map

```
backend/app/
├── main.py           App factory: routers, error handlers, serves the built UI
├── config.py         Settings from environment variables
├── db.py             Engine, Lakebase OAuth token provider, lazy connection
├── migrate.py        Applies migrations/*.sql once, under an advisory lock
├── deps.py           Request dependencies: DB session, current user (identity headers)
├── errors.py         Error types + the single JSON error envelope
├── models.py         SQLAlchemy ORM models
├── schemas.py        Pydantic request/response models (validation)
├── routers/          HTTP endpoints, one file per resource
├── services/         Business logic (permissions, scoring, request state machine)
├── migrations/       001_initial_schema.sql, 002_seed_skill_catalog.sql
└── seed_demo.py      Optional demo data (python -m app.seed_demo)

frontend/src/
├── App.tsx           Layout, navigation, routes, DEV user switcher
├── api.ts            Typed API client + error handling
├── context.tsx       Current user, skill catalogue, request counts
├── pages/            Discover, Requests, Projects, ProjectDetail, People, Consultant, Profile
└── components/       SkillMultiSelect, RequestForm, RequestCard, shared UI bits
```

## 3. Data model

```mermaid
erDiagram
    consultants ||--o{ consultant_skills : "has"
    skills      ||--o{ consultant_skills : "rated in"
    consultants ||--o{ project_members   : "staffed on"
    projects    ||--o{ project_members   : "has"
    projects    ||--o{ project_skills    : "uses"
    skills      ||--o{ project_skills    : "used by"
    consultants ||--o{ knowledge_requests : "sends (requester)"
    consultants ||--o{ knowledge_requests : "receives (recipient)"
    skills      |o--o{ knowledge_requests : "about"
    projects    |o--o{ knowledge_requests : "context"

    consultants { uuid id PK
                  varchar email UK "case-insensitive"
                  varchar display_name
                  varchar title
                  varchar timezone "IANA, validated"
                  varchar region
                  text bio }
    skills { uuid id PK
             varchar name UK "case-insensitive"
             varchar category }
    consultant_skills { uuid consultant_id PK,FK
                        uuid skill_id PK,FK
                        smallint proficiency "1-5 CHECK"
                        smallint years_experience "0-50 CHECK" }
    projects { uuid id PK
               varchar name
               varchar client_name
               varchar industry
               varchar status "active|completed"
               date start_date
               date end_date "CHECK >= start"
               uuid created_by FK }
    project_members { uuid project_id PK,FK
                      uuid consultant_id PK,FK
                      varchar role }
    project_skills { uuid project_id PK,FK
                     uuid skill_id PK,FK }
    knowledge_requests { uuid id PK
                         uuid requester_id FK
                         uuid recipient_id FK "CHECK <> requester"
                         uuid skill_id FK
                         uuid project_id FK
                         varchar request_type "session|review"
                         varchar topic
                         text message
                         varchar status "pending|accepted|declined|completed|cancelled"
                         text response_note
                         timestamptz responded_at }
```

* Three **many-to-many** relationships are modelled with junction tables using composite primary keys:
  consultant↔skill (with proficiency attributes), project↔consultant (with role), project↔skill.
* Integrity is enforced **in the database** (FKs with `CASCADE`/`SET NULL`, `CHECK` constraints,
  case-insensitive unique indexes) *and* in the API (Pydantic validation) - defense in depth.
* Schema changes are plain numbered SQL files (`backend/app/migrations/`), applied once at startup and
  recorded in `schema_migrations`, guarded by a Postgres advisory lock. `002` seeds a skill catalogue.
* Everything lives in one Postgres schema chosen by `DB_SCHEMA` (`matchmaker` deployed, `matchmaker_dev`
  locally, a random `mm_test_*` schema for tests).

## 4. API design

REST, JSON, resource-oriented, all under `/api` (interactive docs at **`/docs`**). Every error uses one
envelope:

```json
{ "error": { "code": "not_found", "message": "Project not found", "details": null } }
```

| Status | Meaning |
|---|---|
| `400` | Bad reference (e.g. unknown skill id) |
| `401` | Not signed in |
| `403` | Signed in but not allowed (e.g. editing a project you're not on) |
| `404` | Not found - also used to hide other people's private requests |
| `409` | Conflict: duplicate, or an illegal request status change |
| `422` | Validation failed (`details` lists the fields) |
| `503` | Database unavailable |

| Method & path | Purpose |
|---|---|
| `GET /canary` | Returns the plain text `A canary in the coal mine is an early warning sign of danger.` |
| `GET /api/health` | Liveness + database connectivity |
| `GET /api/me` · `PUT /api/me` | My profile (auto-created on first visit) |
| `PUT /api/me/skills/{skill_id}` · `DELETE …` | Add/update/remove one of my skills (proficiency 1-5, years) |
| `GET /api/consultants?q=&skill_id=` · `GET /api/consultants/{id}` | Directory and profiles |
| `GET /api/skills?q=` · `POST /api/skills` | Skill catalogue (with #consultants per skill) / add a skill |
| `GET /api/projects?q=&status=&mine=` · `POST /api/projects` | List / register an engagement (creator becomes a member) |
| `GET · PATCH · DELETE /api/projects/{id}` | View (anyone) / edit (members) / delete (creator) |
| `POST /api/projects/{id}/members` · `DELETE …/members/{cid}` | Manage the team (members only; creator can't be removed) |
| `PUT /api/projects/{id}/skills` | Replace the project's tech stack |
| `GET /api/discover?skill_ids=…&min_proficiency=&match_all=&timezone=&region=` | Ranked, explained peer matches (never includes you) |
| `POST /api/requests` | Request a `session` or `review` from a peer |
| `GET /api/requests?box=inbox\|outbox\|all&status=` · `GET /api/requests/counts` | My requests / nav badge counts |
| `PATCH /api/requests/{id}` | Change status (+ optional note) |

### Discovery scoring

Deliberately simple and explainable. For each requested skill a person has:

```
score = proficiency × 20  +  min(years, 10) × 2  +  15 (if they used it on a registered project)
```

Results are ranked by **how many of the requested skills they cover**, then by total score. Each result
carries a human-readable reason per skill, e.g. *"MLflow: Expert (5/5, 5 yrs) - used on Churn Prediction
Platform"*.

### Request lifecycle

Enforced server-side; the API returns `allowed_actions` with each request so the UI only shows valid
buttons.

```
pending ──accept (recipient)──▶ accepted ──complete (either)──▶ completed
   │  └──decline (recipient)──▶ declined          └──cancel (requester)──▶ cancelled
   └────cancel (requester)───▶ cancelled
```

## 5. UI components

* **Top bar** - navigation (Discover, Requests with a pending badge, Projects, People, My profile).
* **Discover** - skill chip picker (type-ahead), minimum level, timezone and "must have all" filters;
  result cards show score, per-skill proficiency meter, project evidence and a **Request help** button.
* **Request form (modal)** - session vs review, topic, skill, related project, message, timeframe.
* **Requests** - Inbox / Sent tabs, status filter; each card shows only the actions allowed for you.
* **Projects** - searchable cards; **project detail** with team management and tech-stack editor.
* **People** - directory; **consultant page** with skills, projects and Request help.
* **My profile** - profile form (IANA timezone picker) and skills table (inline level edit, add/remove,
  add a new skill to the catalogue). New users are routed here first.

## 6. Deployment architecture

The Declarative Automation Bundle (`databricks.yml` + `resources/`) declares everything as code:

* `database_instances.matchmaker_db` - the Lakebase Postgres instance (`CU_1`).
* `apps.matchmaker_app` - the Databricks App, sourced from `backend/` (which contains the built UI in
  `static/`), with a `database` resource granting its service principal `CAN_CONNECT_AND_CREATE` on
  `databricks_postgres`. The app creates and migrates its `matchmaker` schema on startup.

No workspace URL, token or password appears in the bundle; it uses whatever Databricks CLI profile you
deploy with.

## 7. Possible next steps

* Lakehouse analytics: register the Lakebase database in Unity Catalog and build a skill-supply vs.
  request-demand dashboard (which skills are most requested but scarce).
* Notifications (email/Slack) on new requests; calendar links for accepted sessions.
* Skill endorsements by peers after a completed session.

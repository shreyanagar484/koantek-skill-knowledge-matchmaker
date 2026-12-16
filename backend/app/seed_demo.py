"""Load demo consultants, projects and requests for a stakeholder walkthrough.

    python -m app.seed_demo            # uses backend/.env settings (DB_SCHEMA etc.)

Idempotent: re-running updates the same demo people (emails @demo.example.com).
"""
from __future__ import annotations

from sqlalchemy import func, select

from .config import Settings
from .db import Database
from .deps import Identity
from .models import KnowledgeRequest, Project, Skill
from .schemas import ConsultantSkillUpsert, ConsultantUpdate, KnowledgeRequestCreate, ProjectCreate
from .services import consultants, projects, requests

PEOPLE = [
    ("priya.sharma", "Priya Sharma", "Principal Data Engineer", "Asia/Kolkata", "India",
     {"Apache Spark": (5, 9), "Delta Lake": (5, 6), "Structured Streaming": (4, 4), "Unity Catalog": (3, 2)}),
    ("marcus.lee", "Marcus Lee", "ML Engineer", "America/New_York", "North America",
     {"MLflow": (5, 5), "Model Serving": (4, 3), "Feature Engineering": (4, 4), "Python": (5, 10)}),
    ("sofia.garcia", "Sofia Garcia", "Data Governance Lead", "Europe/Madrid", "Europe",
     {"Unity Catalog": (5, 3), "Data Governance": (5, 8), "Databricks SQL": (4, 5)}),
    ("kenji.tanaka", "Kenji Tanaka", "GenAI Architect", "Asia/Tokyo", "APAC",
     {"Generative AI / LLMs": (5, 3), "Vector Search": (4, 2), "Mosaic AI Agent Framework": (4, 1), "MLflow": (3, 3)}),
    ("amara.okafor", "Amara Okafor", "Analytics Engineer", "Europe/London", "Europe",
     {"dbt": (5, 5), "SQL": (5, 9), "Power BI": (4, 6), "Databricks SQL": (3, 2)}),
]

PROJECTS = [
    ("priya.sharma", "Real-time Inventory Lakehouse", "Northwind Retail", "Retail", "Tech Lead",
     ["Apache Spark", "Structured Streaming", "Delta Lake"]),
    ("marcus.lee", "Churn Prediction Platform", "Contoso Telecom", "Telecommunications", "ML Lead",
     ["MLflow", "Model Serving", "Feature Engineering"]),
    ("sofia.garcia", "Unity Catalog Migration", "Fabrikam Health", "Healthcare", "Governance Lead",
     ["Unity Catalog", "Data Governance"]),
    ("kenji.tanaka", "Claims Assistant (RAG)", "Tailspin Insurance", "Insurance", "Architect",
     ["Generative AI / LLMs", "Vector Search", "Mosaic AI Agent Framework"]),
]


def _skill_ids(db, names):
    rows = db.execute(select(Skill.name, Skill.id).where(Skill.name.in_(names))).all()
    return {n: i for n, i in rows}


def seed(database: Database) -> None:
    factory = database.ensure()
    if factory is None:
        raise SystemExit(f"Database unavailable: {database.last_error}")
    with factory() as db:
        people = {}
        for handle, name, title, tz, region, skills in PEOPLE:
            me = consultants.get_or_create(db, Identity(f"{handle}@demo.example.com", name))
            consultants.update_profile(db, me, ConsultantUpdate(display_name=name, title=title, timezone=tz, region=region,
                                                               bio=f"{title} at Koantek (demo profile)."))
            ids = _skill_ids(db, list(skills))
            for skill_name, (prof, years) in skills.items():
                consultants.upsert_skill(db, me, ids[skill_name],
                                         ConsultantSkillUpsert(proficiency=prof, years_experience=years))
            people[handle] = me

        for owner, name, client, industry, role, stack in PROJECTS:
            exists = db.scalar(select(Project.id).where(func.lower(Project.name) == name.lower()))
            if exists:
                continue
            projects.create_project(db, people[owner], ProjectCreate(
                name=name, client_name=client, industry=industry, role=role,
                skill_ids=list(_skill_ids(db, stack).values()),
                description=f"Demo engagement for {client}."))

        if not db.scalar(select(func.count()).select_from(KnowledgeRequest)):
            requests.create(db, people["amara.okafor"], KnowledgeRequestCreate(
                recipient_id=people["sofia.garcia"].id, request_type="review",
                skill_id=_skill_ids(db, ["Unity Catalog"])["Unity Catalog"],
                topic="Review row-level security design for finance marts",
                message="We're applying row filters on gold tables. Could you sanity-check the approach?",
                preferred_timeframe="Async, this week"))
            requests.create(db, people["kenji.tanaka"], KnowledgeRequestCreate(
                recipient_id=people["marcus.lee"].id, request_type="session",
                skill_id=_skill_ids(db, ["Model Serving"])["Model Serving"],
                topic="30-min walkthrough of serving endpoint autoscaling",
                message="Our RAG endpoint cold-starts badly; would love to hear what worked for you.",
                preferred_timeframe="Overlap hours JST/EST"))
    print("Demo data loaded:", ", ".join(p[1] for p in PEOPLE))


if __name__ == "__main__":
    db = Database(Settings.from_env())
    try:
        seed(db)
    finally:
        db.dispose()

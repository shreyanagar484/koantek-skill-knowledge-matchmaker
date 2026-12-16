"""Unit tests - no database required."""
import uuid
from datetime import date

import pytest
from pydantic import ValidationError

from app.errors import ConflictError, ForbiddenError
from app.schemas import ConsultantUpdate, KnowledgeRequestCreate, ProjectCreate
from app.services.discovery import SkillEvidence, explain, rank, score_skill
from app.services.requests import allowed_actions, check_transition


# ---------- /canary and offline behaviour ----------
def test_canary_returns_exact_plain_text(offline_client):
    res = offline_client.get("/canary")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/plain")
    assert res.text == "A canary in the coal mine is an early warning sign of danger."


def test_health_reports_database_unavailable(offline_client):
    res = offline_client.get("/api/health")
    assert res.status_code == 503
    assert res.json()["database"] == "unavailable"


def test_api_returns_503_envelope_when_db_down(offline_client):
    res = offline_client.get("/api/me", headers={"X-Forwarded-Email": "a@example.com"})
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "database_unavailable"


def test_unknown_api_route_is_404_json(offline_client):
    res = offline_client.get("/api/does-not-exist")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


# ---------- Discovery scoring ----------
def _ev(prof, years=0, projects=None):
    return SkillEvidence(uuid.uuid4(), "Spark", prof, years, projects or [])


def test_score_rewards_proficiency_experience_and_project_use():
    assert score_skill(_ev(5)) == 100
    assert score_skill(_ev(5, years=3)) == 106
    assert score_skill(_ev(5, years=30)) == 120  # years capped at 10
    assert score_skill(_ev(3, projects=["Acme"])) == 75


def test_rank_prefers_coverage_then_score():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    s1, s2 = uuid.uuid4(), uuid.uuid4()
    evidence = {
        a: [SkillEvidence(s1, "Spark", 5, 10)],  # one skill, very strong
        b: [SkillEvidence(s1, "Spark", 2, 0), SkillEvidence(s2, "MLflow", 2, 0)],  # both skills
        c: [SkillEvidence(s1, "Spark", 3, 0)],
    }
    ranked = rank(evidence, requested=2, match_all=False)
    assert [r[0] for r in ranked] == [b, a, c]
    only_full = rank(evidence, requested=2, match_all=True)
    assert [r[0] for r in only_full] == [b]


def test_explain_is_human_readable():
    text = explain(SkillEvidence(uuid.uuid4(), "Delta Lake", 4, 1, ["Acme Lakehouse"]))
    assert text == "Delta Lake: Advanced (4/5, 1 yr) - used on Acme Lakehouse"


# ---------- Request state machine ----------
@pytest.mark.parametrize(
    "status,role,expected",
    [
        ("pending", "recipient", ["accepted", "declined"]),
        ("pending", "requester", ["cancelled"]),
        ("accepted", "recipient", ["completed"]),
        ("accepted", "requester", ["completed", "cancelled"]),
        ("declined", "recipient", []),
        ("completed", "requester", []),
    ],
)
def test_allowed_actions(status, role, expected):
    assert allowed_actions(status, role) == expected


def test_requester_cannot_accept_own_request():
    with pytest.raises(ForbiddenError):
        check_transition("pending", "accepted", "requester")


def test_terminal_states_cannot_change():
    with pytest.raises(ConflictError):
        check_transition("declined", "accepted", "recipient")
    with pytest.raises(ConflictError):
        check_transition("pending", "completed", "recipient")


# ---------- Identity ----------
def test_display_name_derivation():
    from app.deps import display_name_from

    assert display_name_from("jane.doe+work@example.com") == "Jane Doe"
    assert display_name_from("ravi_kumar-s") == "Ravi Kumar S"
    assert display_name_from("12345678901234@9876543210987654") is None  # Databricks numeric user id
    assert display_name_from(None) is None


def test_identity_ignores_numeric_forwarded_user(offline_client):
    from fastapi import Request

    from app.deps import get_identity

    scope = {"type": "http", "app": offline_client.app, "headers": [
        (b"x-forwarded-email", b"Jane.D@Example.com"), (b"x-forwarded-user", b"12345678901234@9876543210987654")]}
    ident = get_identity(Request(scope))
    assert ident.email == "jane.d@example.com" and ident.display_name == "Jane D"


# ---------- Migrations ----------
def test_migrations_split_into_statements():
    from app.migrate import migration_files, split_statements

    assert split_statements("-- c;omment\nCREATE TABLE a (x int);\n\nINSERT INTO a VALUES (1);\n") == [
        "CREATE TABLE a (x int)",
        "INSERT INTO a VALUES (1)",
    ]
    initial = split_statements(migration_files()[0].read_text(encoding="utf-8"))
    assert sum(s.startswith("CREATE TABLE") for s in initial) == 7


# ---------- Validation ----------
def test_project_end_date_must_follow_start():
    with pytest.raises(ValidationError):
        ProjectCreate(name="X", client_name="Y", start_date=date(2026, 5, 1), end_date=date(2026, 4, 1))


def test_profile_rejects_unknown_timezone_and_blanks_optional_fields():
    with pytest.raises(ValidationError):
        ConsultantUpdate(display_name="A", timezone="Mars/Olympus")
    ok = ConsultantUpdate(display_name="  Ana  ", timezone="Asia/Kolkata", title="  ")
    assert ok.display_name == "Ana" and ok.title is None


def test_request_topic_min_length_and_type():
    with pytest.raises(ValidationError):
        KnowledgeRequestCreate(recipient_id=uuid.uuid4(), request_type="session", topic="hi", message="m")
    with pytest.raises(ValidationError):
        KnowledgeRequestCreate(recipient_id=uuid.uuid4(), request_type="lunch", topic="Spark tuning", message="m")

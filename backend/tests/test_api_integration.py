"""End-to-end API tests against a real Lakebase/Postgres schema."""
import uuid

import pytest

pytestmark = pytest.mark.integration


def _skill_id(user, name):
    skills = user.get("/api/skills", params={"q": name}).json()
    return next(s["id"] for s in skills if s["name"] == name)


def test_health_and_unauthenticated(db_client):
    assert db_client.get("/api/health").json()["database"] == "ok"
    res = db_client.get("/api/me")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "unauthorized"


def test_profile_is_created_on_first_visit_and_editable(make_user):
    alice = make_user("alice.smith")
    me = alice.get("/api/me").json()
    assert me["email"] == alice.email and me["display_name"] == "Alice Smith"
    res = alice.put("/api/me", json={"display_name": "Alice S.", "title": "Sr. Data Engineer",
                                     "timezone": "America/New_York", "region": "North America"})
    assert res.status_code == 200 and res.json()["title"] == "Sr. Data Engineer"
    bad = alice.put("/api/me", json={"display_name": "", "timezone": "Nowhere/Land"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "validation_error"


def test_skill_catalogue_and_my_skills(make_user):
    bob = make_user("bob")
    seeded = bob.get("/api/skills").json()
    assert any(s["name"] == "Apache Spark" for s in seeded)

    name = f"Photon Tuning {uuid.uuid4().hex[:4]}"
    created = bob.post("/api/skills", json={"name": name, "category": "Performance"})
    assert created.status_code == 201
    dup = bob.post("/api/skills", json={"name": name.upper()})
    assert dup.status_code == 409

    sid = created.json()["id"]
    res = bob.put(f"/api/me/skills/{sid}", json={"proficiency": 4, "years_experience": 3})
    assert res.status_code == 200
    assert res.json()["skills"][0]["proficiency"] == 4
    assert bob.put(f"/api/me/skills/{sid}", json={"proficiency": 9}).status_code == 422
    assert bob.put(f"/api/me/skills/{uuid.uuid4()}", json={"proficiency": 3}).status_code == 404
    assert bob.delete(f"/api/me/skills/{sid}").status_code == 204
    assert bob.delete(f"/api/me/skills/{sid}").status_code == 404


def test_projects_membership_rules(make_user):
    carol, dave = make_user("carol"), make_user("dave")
    spark = _skill_id(carol, "Apache Spark")
    res = carol.post("/api/projects", json={
        "name": "Lakehouse Migration", "client_name": "Acme Corp", "industry": "Retail",
        "role": "Tech Lead", "skill_ids": [spark],
    })
    assert res.status_code == 201
    project = res.json()
    pid = project["id"]
    assert project["is_member"] and project["members"][0]["role"] == "Tech Lead"
    assert [s["name"] for s in project["skills"]] == ["Apache Spark"]

    # Non-members can view but not edit.
    assert dave.get(f"/api/projects/{pid}").status_code == 200
    assert dave.patch(f"/api/projects/{pid}", json={"status": "completed"}).status_code == 403

    # Add Dave; now he can edit, but cannot delete (creator only) or remove the creator.
    assert carol.post(f"/api/projects/{pid}/members", json={"consultant_id": dave.id, "role": "Engineer"}).status_code == 201
    assert carol.post(f"/api/projects/{pid}/members", json={"consultant_id": dave.id}).status_code == 409
    assert dave.patch(f"/api/projects/{pid}", json={"status": "completed"}).json()["status"] == "completed"
    assert dave.patch(f"/api/projects/{pid}", json={"start_date": "2026-05-01", "end_date": "2026-01-01"}).status_code == 422
    assert dave.delete(f"/api/projects/{pid}/members/{carol.id}").status_code == 409
    assert dave.delete(f"/api/projects/{pid}").status_code == 403
    assert carol.put(f"/api/projects/{pid}/skills", json={"skill_ids": [str(uuid.uuid4())]}).status_code == 400

    mine = dave.get("/api/projects", params={"mine": "true"}).json()
    assert [p["id"] for p in mine] == [pid]
    assert carol.delete(f"/api/projects/{pid}").status_code == 204
    assert carol.get(f"/api/projects/{pid}").status_code == 404


def test_discovery_ranks_and_explains(make_user):
    me, expert, novice = make_user("seeker"), make_user("expert"), make_user("novice")
    mlflow = _skill_id(me, "MLflow")
    serving = _skill_id(me, "Model Serving")

    expert.put(f"/api/me/skills/{mlflow}", json={"proficiency": 5, "years_experience": 6})
    expert.put(f"/api/me/skills/{serving}", json={"proficiency": 4, "years_experience": 2})
    expert.post("/api/projects", json={"name": "Fraud Models", "client_name": "Bank", "skill_ids": [mlflow]})
    novice.put(f"/api/me/skills/{mlflow}", json={"proficiency": 2})
    me.put(f"/api/me/skills/{mlflow}", json={"proficiency": 5})  # I'm never in my own results

    results = me.get("/api/discover", params={"skill_ids": [mlflow, serving]}).json()
    emails = [r["consultant"]["email"] for r in results]
    assert emails.index(expert.email) < emails.index(novice.email)
    assert me.email not in emails
    top = next(r for r in results if r["consultant"]["email"] == expert.email)
    assert top["matched_count"] == 2
    assert "Fraud Models" in top["matched_skills"][0]["used_on_projects"] or any(
        "Fraud Models" in s["used_on_projects"] for s in top["matched_skills"]
    )
    assert top["active_projects"] == ["Fraud Models"]

    strict = me.get("/api/discover", params={"skill_ids": [mlflow], "min_proficiency": 4}).json()
    assert novice.email not in [r["consultant"]["email"] for r in strict]
    assert me.get("/api/discover").status_code == 422


def test_knowledge_request_lifecycle(make_user):
    req_user, rec_user, other = make_user("requester"), make_user("recipient"), make_user("outsider")
    spark = _skill_id(req_user, "Apache Spark")
    body = {"recipient_id": rec_user.id, "request_type": "review", "skill_id": spark,
            "topic": "Review my streaming job design", "message": "Could you review the checkpointing?",
            "preferred_timeframe": "This week, async"}

    assert req_user.post("/api/requests", json={**body, "recipient_id": req_user.id}).status_code == 400
    created = req_user.post("/api/requests", json=body)
    assert created.status_code == 201
    r = created.json()
    assert r["status"] == "pending" and r["allowed_actions"] == ["cancelled"]
    assert req_user.post("/api/requests", json=body).status_code == 409  # duplicate pending

    inbox = rec_user.get("/api/requests", params={"box": "inbox"}).json()
    assert [x["id"] for x in inbox] == [r["id"]]
    assert inbox[0]["allowed_actions"] == ["accepted", "declined"]
    assert rec_user.get("/api/requests/counts").json()["inbox_pending"] == 1

    # Privacy and permissions
    assert other.get(f"/api/requests/{r['id']}").status_code == 404
    assert req_user.patch(f"/api/requests/{r['id']}", json={"status": "accepted"}).status_code == 403

    accepted = rec_user.patch(f"/api/requests/{r['id']}", json={"status": "accepted", "response_note": "Thu 3pm UTC?"})
    assert accepted.status_code == 200
    assert accepted.json()["responded_at"] is not None and accepted.json()["response_note"] == "Thu 3pm UTC?"
    assert rec_user.patch(f"/api/requests/{r['id']}", json={"status": "declined"}).status_code == 409
    done = req_user.patch(f"/api/requests/{r['id']}", json={"status": "completed"})
    assert done.json()["status"] == "completed" and done.json()["allowed_actions"] == []


def test_request_project_context_must_be_mine(make_user):
    a, b = make_user("ctx_a"), make_user("ctx_b")
    pid = b.post("/api/projects", json={"name": "B's project", "client_name": "Client"}).json()["id"]
    res = a.post("/api/requests", json={"recipient_id": b.id, "request_type": "session",
                                        "topic": "Context check", "message": "hi", "project_id": pid})
    assert res.status_code == 403

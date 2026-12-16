"""ORM -> API model conversion helpers."""
from __future__ import annotations

import uuid

from ..models import Consultant, Project, Skill
from ..schemas import ConsultantSummary, ProjectMemberOut, ProjectOut, SkillRef


def consultant_summary(c: Consultant) -> ConsultantSummary:
    return ConsultantSummary(
        id=c.id,
        email=c.email,
        display_name=c.display_name,
        title=c.title,
        timezone=c.timezone,
        region=c.region,
    )


def skill_ref(s: Skill) -> SkillRef:
    return SkillRef(id=s.id, name=s.name, category=s.category)


def project_out(p: Project, viewer_id: uuid.UUID | None = None) -> ProjectOut:
    members = sorted(p.members, key=lambda m: m.consultant.display_name.lower())
    return ProjectOut(
        id=p.id,
        name=p.name,
        client_name=p.client_name,
        industry=p.industry,
        description=p.description,
        status=p.status,  # type: ignore[arg-type]
        start_date=p.start_date,
        end_date=p.end_date,
        created_by=p.created_by,
        created_at=p.created_at,
        updated_at=p.updated_at,
        members=[ProjectMemberOut(consultant=consultant_summary(m.consultant), role=m.role) for m in members],
        skills=[skill_ref(s) for s in p.skills],
        is_member=viewer_id is not None and any(m.consultant_id == viewer_id for m in p.members),
    )

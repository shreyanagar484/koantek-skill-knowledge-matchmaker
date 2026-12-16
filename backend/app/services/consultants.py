"""Consultant profiles and their skills."""
from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from ..deps import Identity
from ..errors import NotFoundError
from ..models import Consultant, ConsultantSkill, Project, ProjectMember, Skill
from ..schemas import (
    ConsultantDetail,
    ConsultantListItem,
    ConsultantSkillOut,
    ConsultantSkillUpsert,
    ConsultantUpdate,
    MembershipOut,
)
from .mappers import consultant_summary


def _by_email(db: Session, email: str) -> Consultant | None:
    return db.scalar(select(Consultant).where(func.lower(Consultant.email) == email.lower()))


def get_or_create(db: Session, identity: Identity) -> Consultant:
    """Just-in-time provisioning: the first visit of a signed-in user creates their profile."""
    consultant = _by_email(db, identity.email)
    if consultant is not None:
        if not any(ch.isalpha() for ch in consultant.display_name):  # repair ids stored as names
            consultant.display_name = identity.display_name
            db.commit()
        return consultant
    consultant = Consultant(email=identity.email, display_name=identity.display_name)
    db.add(consultant)
    try:
        db.commit()
    except IntegrityError:  # another request created it concurrently
        db.rollback()
        consultant = _by_email(db, identity.email)
        if consultant is None:  # pragma: no cover
            raise
    return consultant


def get(db: Session, consultant_id: uuid.UUID) -> Consultant:
    consultant = db.scalar(
        select(Consultant)
        .where(Consultant.id == consultant_id)
        .options(
            selectinload(Consultant.skills).joinedload(ConsultantSkill.skill),
            selectinload(Consultant.memberships).joinedload(ProjectMember.project),
        )
        .execution_options(populate_existing=True)
    )
    if consultant is None:
        raise NotFoundError("Consultant not found")
    return consultant


def detail(db: Session, consultant_id: uuid.UUID) -> ConsultantDetail:
    c = get(db, consultant_id)
    skills = sorted(c.skills, key=lambda cs: (-cs.proficiency, cs.skill.name.lower()))
    memberships = sorted(
        c.memberships, key=lambda m: (m.project.status != "active", m.project.name.lower())
    )
    return ConsultantDetail(
        **consultant_summary(c).model_dump(),
        bio=c.bio,
        created_at=c.created_at,
        skills=[
            ConsultantSkillOut(
                skill_id=cs.skill_id,
                name=cs.skill.name,
                category=cs.skill.category,
                proficiency=cs.proficiency,
                years_experience=cs.years_experience,
            )
            for cs in skills
        ],
        projects=[
            MembershipOut(
                project_id=m.project_id,
                project_name=m.project.name,
                client_name=m.project.client_name,
                status=m.project.status,  # type: ignore[arg-type]
                role=m.role,
            )
            for m in memberships
        ],
    )


def update_profile(db: Session, me: Consultant, data: ConsultantUpdate) -> ConsultantDetail:
    for field, value in data.model_dump().items():
        setattr(me, field, value)
    db.commit()
    return detail(db, me.id)


def list_consultants(
    db: Session, *, q: str | None, skill_id: uuid.UUID | None, limit: int, offset: int
) -> list[ConsultantListItem]:
    stmt = select(Consultant).options(selectinload(Consultant.skills).joinedload(ConsultantSkill.skill))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Consultant.display_name.ilike(like),
                Consultant.email.ilike(like),
                Consultant.title.ilike(like),
                Consultant.region.ilike(like),
            )
        )
    if skill_id:
        stmt = stmt.where(
            Consultant.id.in_(select(ConsultantSkill.consultant_id).where(ConsultantSkill.skill_id == skill_id))
        )
    consultants = db.scalars(stmt.order_by(func.lower(Consultant.display_name)).limit(limit).offset(offset)).all()

    ids = [c.id for c in consultants]
    active_counts: dict[uuid.UUID, int] = {}
    if ids:
        rows = db.execute(
            select(ProjectMember.consultant_id, func.count())
            .join(Project, Project.id == ProjectMember.project_id)
            .where(ProjectMember.consultant_id.in_(ids), Project.status == "active")
            .group_by(ProjectMember.consultant_id)
        ).all()
        active_counts = {cid: n for cid, n in rows}

    items = []
    for c in consultants:
        top = sorted(c.skills, key=lambda cs: (-cs.proficiency, cs.skill.name.lower()))[:5]
        items.append(
            ConsultantListItem(
                **consultant_summary(c).model_dump(),
                top_skills=[cs.skill.name for cs in top],
                active_project_count=active_counts.get(c.id, 0),
            )
        )
    return items


def upsert_skill(
    db: Session, me: Consultant, skill_id: uuid.UUID, data: ConsultantSkillUpsert
) -> ConsultantDetail:
    if db.get(Skill, skill_id) is None:
        raise NotFoundError("Skill not found")
    existing = db.get(ConsultantSkill, (me.id, skill_id))
    if existing is None:
        db.add(
            ConsultantSkill(
                consultant_id=me.id,
                skill_id=skill_id,
                proficiency=data.proficiency,
                years_experience=data.years_experience,
            )
        )
    else:
        existing.proficiency = data.proficiency
        existing.years_experience = data.years_experience
    db.commit()
    db.expire(me)
    return detail(db, me.id)


def remove_skill(db: Session, me: Consultant, skill_id: uuid.UUID) -> None:
    existing = db.get(ConsultantSkill, (me.id, skill_id))
    if existing is None:
        raise NotFoundError("You have not listed this skill")
    db.delete(existing)
    db.commit()

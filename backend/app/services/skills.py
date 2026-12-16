"""Shared skill catalogue."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ConflictError
from ..models import ConsultantSkill, Skill
from ..schemas import SkillCreate, SkillOut


def list_skills(db: Session, q: str | None = None) -> list[SkillOut]:
    counts = (
        select(ConsultantSkill.skill_id, func.count().label("n"))
        .group_by(ConsultantSkill.skill_id)
        .subquery()
    )
    stmt = select(Skill, func.coalesce(counts.c.n, 0)).outerjoin(counts, counts.c.skill_id == Skill.id)
    if q:
        stmt = stmt.where(Skill.name.ilike(f"%{q.strip()}%"))
    stmt = stmt.order_by(Skill.category, func.lower(Skill.name))
    return [
        SkillOut(id=s.id, name=s.name, category=s.category, consultant_count=n)
        for s, n in db.execute(stmt).all()
    ]


def create_skill(db: Session, data: SkillCreate) -> SkillOut:
    name = " ".join(data.name.split())
    existing = db.scalar(select(Skill).where(func.lower(Skill.name) == name.lower()))
    if existing is not None:
        raise ConflictError(
            f"Skill '{existing.name}' already exists",
            details={"id": str(existing.id), "name": existing.name},
        )
    skill = Skill(name=name, category=" ".join(data.category.split()))
    db.add(skill)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError(f"Skill '{name}' already exists") from None
    return SkillOut(id=skill.id, name=skill.name, category=skill.category, consultant_count=0)

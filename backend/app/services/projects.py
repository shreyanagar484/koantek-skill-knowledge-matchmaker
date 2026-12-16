"""Client engagements ("islands"), their members and tech stack.

Rules:
* Anyone signed in can view projects (that's the point - discovering other islands).
* Only project members can edit a project, its members or its skills.
* Only the creator can delete a project; the creator cannot be removed from it.
"""
from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from ..models import Consultant, Project, ProjectMember, Skill
from ..schemas import ProjectCreate, ProjectMemberAdd, ProjectOut, ProjectSkillsSet, ProjectUpdate
from .mappers import project_out


def _load(db: Session, project_id: uuid.UUID) -> Project:
    project = db.scalar(
        select(Project)
        .where(Project.id == project_id)
        .options(
            selectinload(Project.members).joinedload(ProjectMember.consultant),
            selectinload(Project.skills),
        )
        .execution_options(populate_existing=True)
    )
    if project is None:
        raise NotFoundError("Project not found")
    return project


def _require_member(project: Project, me: Consultant) -> None:
    if not any(m.consultant_id == me.id for m in project.members):
        raise ForbiddenError("Only members of this project can change it")


def _skills_by_ids(db: Session, ids: list[uuid.UUID]) -> list[Skill]:
    unique = list(dict.fromkeys(ids))
    if not unique:
        return []
    skills = db.scalars(select(Skill).where(Skill.id.in_(unique))).all()
    missing = set(unique) - {s.id for s in skills}
    if missing:
        raise BadRequestError("Unknown skill ids", details=sorted(str(m) for m in missing))
    return list(skills)


def list_projects(
    db: Session, me: Consultant, *, q: str | None, status: str | None, mine: bool, skill_id: uuid.UUID | None
) -> list[ProjectOut]:
    stmt = select(Project).options(
        selectinload(Project.members).joinedload(ProjectMember.consultant),
        selectinload(Project.skills),
    )
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Project.name.ilike(like), Project.client_name.ilike(like), Project.industry.ilike(like))
        )
    if status:
        stmt = stmt.where(Project.status == status)
    if mine:
        stmt = stmt.where(
            Project.id.in_(select(ProjectMember.project_id).where(ProjectMember.consultant_id == me.id))
        )
    if skill_id:
        stmt = stmt.where(Project.skills.any(Skill.id == skill_id))
    stmt = stmt.order_by(Project.status, func.lower(Project.name))
    return [project_out(p, me.id) for p in db.scalars(stmt).unique().all()]


def get_project(db: Session, me: Consultant, project_id: uuid.UUID) -> ProjectOut:
    return project_out(_load(db, project_id), me.id)


def create_project(db: Session, me: Consultant, data: ProjectCreate) -> ProjectOut:
    project = Project(
        name=data.name,
        client_name=data.client_name,
        industry=data.industry,
        description=data.description,
        status=data.status,
        start_date=data.start_date,
        end_date=data.end_date,
        created_by=me.id,
    )
    project.skills = _skills_by_ids(db, data.skill_ids)
    project.members.append(ProjectMember(consultant_id=me.id, role=data.role))
    db.add(project)
    db.commit()
    return get_project(db, me, project.id)


def update_project(db: Session, me: Consultant, project_id: uuid.UUID, data: ProjectUpdate) -> ProjectOut:
    project = _load(db, project_id)
    _require_member(project, me)
    changes = data.model_dump(exclude_unset=True)
    for required in ("name", "client_name", "status"):
        if required in changes and changes[required] is None:
            raise BadRequestError(f"{required} cannot be empty")
    start = changes.get("start_date", project.start_date)
    end = changes.get("end_date", project.end_date)
    if start and end and end < start:
        raise BadRequestError("end_date must be on or after start_date")
    for field, value in changes.items():
        setattr(project, field, value)
    db.commit()
    return get_project(db, me, project_id)


def delete_project(db: Session, me: Consultant, project_id: uuid.UUID) -> None:
    project = _load(db, project_id)
    if project.created_by != me.id:
        raise ForbiddenError("Only the project creator can delete it")
    db.delete(project)
    db.commit()


def add_member(db: Session, me: Consultant, project_id: uuid.UUID, data: ProjectMemberAdd) -> ProjectOut:
    project = _load(db, project_id)
    _require_member(project, me)
    if db.get(Consultant, data.consultant_id) is None:
        raise NotFoundError("Consultant not found")
    if any(m.consultant_id == data.consultant_id for m in project.members):
        raise ConflictError("That consultant is already on this project")
    project.members.append(ProjectMember(consultant_id=data.consultant_id, role=data.role))
    db.commit()
    return get_project(db, me, project_id)


def remove_member(db: Session, me: Consultant, project_id: uuid.UUID, consultant_id: uuid.UUID) -> ProjectOut:
    project = _load(db, project_id)
    _require_member(project, me)
    if consultant_id == project.created_by:
        raise ConflictError("The project creator cannot be removed")
    member = next((m for m in project.members if m.consultant_id == consultant_id), None)
    if member is None:
        raise NotFoundError("That consultant is not on this project")
    project.members.remove(member)
    db.commit()
    return get_project(db, me, project_id)


def set_skills(db: Session, me: Consultant, project_id: uuid.UUID, data: ProjectSkillsSet) -> ProjectOut:
    project = _load(db, project_id)
    _require_member(project, me)
    project.skills = _skills_by_ids(db, data.skill_ids)
    db.commit()
    return get_project(db, me, project_id)


def load_with_members(db: Session, project_id: uuid.UUID) -> Project:
    """Used by other services (e.g. requests) to validate project context."""
    return _load(db, project_id)

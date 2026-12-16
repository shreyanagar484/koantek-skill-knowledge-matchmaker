import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ..deps import get_current_consultant, get_db
from ..models import Consultant
from ..schemas import ProjectCreate, ProjectMemberAdd, ProjectOut, ProjectSkillsSet, ProjectUpdate
from ..services import projects as service

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut], summary="List client engagements")
def list_projects(
    q: str | None = Query(default=None, max_length=100),
    status_: Literal["active", "completed"] | None = Query(default=None, alias="status"),
    mine: bool = False,
    skill_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.list_projects(db, me, q=q, status=status_, mine=mine, skill_id=skill_id)


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED, summary="Register a project")
def create_project(
    data: ProjectCreate, db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)
):
    return service.create_project(db, me, data)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: uuid.UUID, db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)):
    return service.get_project(db, me, project_id)


@router.patch("/{project_id}", response_model=ProjectOut, summary="Update a project (members only)")
def update_project(
    project_id: uuid.UUID,
    data: ProjectUpdate,
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.update_project(db, me, project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a project (creator only)")
def delete_project(
    project_id: uuid.UUID, db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)
):
    service.delete_project(db, me, project_id)


@router.post("/{project_id}/members", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def add_member(
    project_id: uuid.UUID,
    data: ProjectMemberAdd,
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.add_member(db, me, project_id, data)


@router.delete("/{project_id}/members/{consultant_id}", response_model=ProjectOut)
def remove_member(
    project_id: uuid.UUID,
    consultant_id: uuid.UUID,
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.remove_member(db, me, project_id, consultant_id)


@router.put("/{project_id}/skills", response_model=ProjectOut, summary="Replace the project's tech stack")
def set_skills(
    project_id: uuid.UUID,
    data: ProjectSkillsSet,
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.set_skills(db, me, project_id, data)

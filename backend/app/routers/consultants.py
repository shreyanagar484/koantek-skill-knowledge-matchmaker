import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ..deps import get_current_consultant, get_db
from ..models import Consultant
from ..schemas import ConsultantDetail, ConsultantListItem, ConsultantSkillUpsert, ConsultantUpdate
from ..services import consultants as service

router = APIRouter(prefix="/api", tags=["consultants"])


@router.get("/me", response_model=ConsultantDetail, summary="My profile (created on first sign-in)")
def get_me(db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)):
    return service.detail(db, me.id)


@router.put("/me", response_model=ConsultantDetail, summary="Update my profile")
def update_me(
    data: ConsultantUpdate, db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)
):
    return service.update_profile(db, me, data)


@router.put("/me/skills/{skill_id}", response_model=ConsultantDetail, summary="Add or update one of my skills")
def upsert_my_skill(
    skill_id: uuid.UUID,
    data: ConsultantSkillUpsert,
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.upsert_skill(db, me, skill_id, data)


@router.delete("/me/skills/{skill_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove one of my skills")
def delete_my_skill(
    skill_id: uuid.UUID, db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)
):
    service.remove_skill(db, me, skill_id)


@router.get("/consultants", response_model=list[ConsultantListItem], summary="Consultant directory")
def list_consultants(
    q: str | None = Query(default=None, max_length=100),
    skill_id: uuid.UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: Consultant = Depends(get_current_consultant),
):
    return service.list_consultants(db, q=q, skill_id=skill_id, limit=limit, offset=offset)


@router.get("/consultants/{consultant_id}", response_model=ConsultantDetail, summary="A consultant's profile")
def get_consultant(
    consultant_id: uuid.UUID, db: Session = Depends(get_db), _: Consultant = Depends(get_current_consultant)
):
    return service.detail(db, consultant_id)

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ..deps import get_current_consultant, get_db
from ..models import Consultant
from ..schemas import SkillCreate, SkillOut
from ..services import skills as service

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.get("", response_model=list[SkillOut], summary="Skill catalogue with number of consultants per skill")
def list_skills(
    q: str | None = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
    _: Consultant = Depends(get_current_consultant),
):
    return service.list_skills(db, q)


@router.post("", response_model=SkillOut, status_code=status.HTTP_201_CREATED, summary="Add a skill to the catalogue")
def create_skill(data: SkillCreate, db: Session = Depends(get_db), _: Consultant = Depends(get_current_consultant)):
    return service.create_skill(db, data)

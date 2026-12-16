import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..deps import get_current_consultant, get_db
from ..models import Consultant
from ..schemas import DiscoveryResult
from ..services import discovery as service

router = APIRouter(prefix="/api", tags=["discovery"])


@router.get("/discover", response_model=list[DiscoveryResult], summary="Find peers with the skills you need")
def discover(
    skill_ids: list[uuid.UUID] = Query(..., min_length=1, max_length=10),
    min_proficiency: int = Query(default=1, ge=1, le=5),
    match_all: bool = False,
    timezone: str | None = Query(default=None, max_length=64),
    region: str | None = Query(default=None, max_length=64),
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.discover(
        db,
        me,
        skill_ids=skill_ids,
        min_proficiency=min_proficiency,
        match_all=match_all,
        timezone=timezone or None,
        region=region or None,
    )

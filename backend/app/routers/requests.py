import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ..deps import get_current_consultant, get_db
from ..models import Consultant
from ..schemas import (
    KnowledgeRequestCreate,
    KnowledgeRequestOut,
    KnowledgeRequestUpdate,
    RequestCounts,
    RequestStatus,
)
from ..services import requests as service

router = APIRouter(prefix="/api/requests", tags=["knowledge requests"])


@router.post("", response_model=KnowledgeRequestOut, status_code=status.HTTP_201_CREATED,
             summary="Request a knowledge-sharing session or technical review")
def create_request(
    data: KnowledgeRequestCreate, db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)
):
    return service.create(db, me, data)


@router.get("", response_model=list[KnowledgeRequestOut], summary="My requests (inbox = received, outbox = sent)")
def list_requests(
    box: Literal["inbox", "outbox", "all"] = "all",
    status_: RequestStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.list_for(db, me, box=box, status=status_)


@router.get("/counts", response_model=RequestCounts, summary="Badge counts for the navigation bar")
def request_counts(db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)):
    return service.counts(db, me)


@router.get("/{request_id}", response_model=KnowledgeRequestOut)
def get_request(request_id: uuid.UUID, db: Session = Depends(get_db), me: Consultant = Depends(get_current_consultant)):
    return service.get(db, me, request_id)


@router.patch("/{request_id}", response_model=KnowledgeRequestOut,
              summary="Accept, decline, complete or cancel a request")
def update_request(
    request_id: uuid.UUID,
    data: KnowledgeRequestUpdate,
    db: Session = Depends(get_db),
    me: Consultant = Depends(get_current_consultant),
):
    return service.update_status(db, me, request_id, data)

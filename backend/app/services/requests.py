"""Knowledge-sharing requests (async sessions / technical reviews) and their lifecycle.

State machine (who may perform each transition):

    pending  --accepted-->  accepted   (recipient)
    pending  --declined-->  declined   (recipient)
    pending  --cancelled--> cancelled  (requester)
    accepted --completed--> completed  (requester or recipient)
    accepted --cancelled--> cancelled  (requester)

declined / completed / cancelled are terminal.
"""
from __future__ import annotations

import uuid
from typing import Literal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from ..models import Consultant, KnowledgeRequest, Skill
from ..schemas import (
    KnowledgeRequestCreate,
    KnowledgeRequestOut,
    KnowledgeRequestUpdate,
    ProjectRef,
    RequestCounts,
)
from . import projects as project_service
from .mappers import consultant_summary, skill_ref

Role = Literal["requester", "recipient"]

TRANSITIONS: dict[tuple[str, str], set[Role]] = {
    ("pending", "accepted"): {"recipient"},
    ("pending", "declined"): {"recipient"},
    ("pending", "cancelled"): {"requester"},
    ("accepted", "completed"): {"requester", "recipient"},
    ("accepted", "cancelled"): {"requester"},
}
TERMINAL = {"declined", "completed", "cancelled"}


def allowed_actions(status: str, role: Role) -> list[str]:
    return [target for (src, target), roles in TRANSITIONS.items() if src == status and role in roles]


def check_transition(current: str, target: str, role: Role) -> None:
    """Raise if `role` may not move a request from `current` to `target`."""
    roles = TRANSITIONS.get((current, target))
    if roles is None:
        raise ConflictError(f"A {current} request cannot become {target}")
    if role not in roles:
        who = " or ".join(sorted(roles))
        raise ForbiddenError(f"Only the {who} can mark this request as {target}")


def _role(req: KnowledgeRequest, me: Consultant) -> Role | None:
    if req.requester_id == me.id:
        return "requester"
    if req.recipient_id == me.id:
        return "recipient"
    return None


def to_out(req: KnowledgeRequest, me: Consultant) -> KnowledgeRequestOut:
    role = _role(req, me)
    assert role is not None
    return KnowledgeRequestOut(
        id=req.id,
        requester=consultant_summary(req.requester),
        recipient=consultant_summary(req.recipient),
        skill=skill_ref(req.skill) if req.skill else None,
        project=ProjectRef(id=req.project.id, name=req.project.name) if req.project else None,
        request_type=req.request_type,  # type: ignore[arg-type]
        topic=req.topic,
        message=req.message,
        preferred_timeframe=req.preferred_timeframe,
        status=req.status,  # type: ignore[arg-type]
        response_note=req.response_note,
        created_at=req.created_at,
        updated_at=req.updated_at,
        responded_at=req.responded_at,
        my_role=role,
        allowed_actions=allowed_actions(req.status, role),  # type: ignore[arg-type]
    )


def _get_visible(db: Session, me: Consultant, request_id: uuid.UUID) -> KnowledgeRequest:
    req = db.get(KnowledgeRequest, request_id, populate_existing=True)
    # Requests are private to the two participants; hide existence from everyone else.
    if req is None or _role(req, me) is None:
        raise NotFoundError("Request not found")
    return req


def create(db: Session, me: Consultant, data: KnowledgeRequestCreate) -> KnowledgeRequestOut:
    if data.recipient_id == me.id:
        raise BadRequestError("You cannot send a request to yourself")
    if db.get(Consultant, data.recipient_id) is None:
        raise NotFoundError("Recipient not found")
    if data.skill_id and db.get(Skill, data.skill_id) is None:
        raise NotFoundError("Skill not found")
    if data.project_id:
        project = project_service.load_with_members(db, data.project_id)
        if not any(m.consultant_id == me.id for m in project.members):
            raise ForbiddenError("You can only reference projects you are a member of")

    duplicate = db.scalar(
        select(KnowledgeRequest.id).where(
            KnowledgeRequest.requester_id == me.id,
            KnowledgeRequest.recipient_id == data.recipient_id,
            KnowledgeRequest.status == "pending",
            func.lower(KnowledgeRequest.topic) == data.topic.lower(),
        )
    )
    if duplicate:
        raise ConflictError("You already have a pending request to this person on the same topic")

    req = KnowledgeRequest(
        requester_id=me.id,
        recipient_id=data.recipient_id,
        skill_id=data.skill_id,
        project_id=data.project_id,
        request_type=data.request_type,
        topic=data.topic,
        message=data.message,
        preferred_timeframe=data.preferred_timeframe,
        status="pending",
    )
    db.add(req)
    db.commit()
    return to_out(_get_visible(db, me, req.id), me)


def list_for(
    db: Session, me: Consultant, *, box: Literal["inbox", "outbox", "all"], status: str | None
) -> list[KnowledgeRequestOut]:
    stmt = select(KnowledgeRequest)
    if box == "inbox":
        stmt = stmt.where(KnowledgeRequest.recipient_id == me.id)
    elif box == "outbox":
        stmt = stmt.where(KnowledgeRequest.requester_id == me.id)
    else:
        stmt = stmt.where(or_(KnowledgeRequest.recipient_id == me.id, KnowledgeRequest.requester_id == me.id))
    if status:
        stmt = stmt.where(KnowledgeRequest.status == status)
    stmt = stmt.order_by(KnowledgeRequest.status != "pending", KnowledgeRequest.created_at.desc()).limit(200)
    return [to_out(r, me) for r in db.scalars(stmt).unique().all()]


def get(db: Session, me: Consultant, request_id: uuid.UUID) -> KnowledgeRequestOut:
    return to_out(_get_visible(db, me, request_id), me)


def update_status(
    db: Session, me: Consultant, request_id: uuid.UUID, data: KnowledgeRequestUpdate
) -> KnowledgeRequestOut:
    req = _get_visible(db, me, request_id)
    role = _role(req, me)
    assert role is not None
    check_transition(req.status, data.status, role)
    req.status = data.status
    if data.response_note is not None:
        req.response_note = data.response_note
    if req.responded_at is None and data.status in {"accepted", "declined"}:
        req.responded_at = func.now()
    db.commit()
    return to_out(_get_visible(db, me, request_id), me)


def counts(db: Session, me: Consultant) -> RequestCounts:
    def _count(*where) -> int:
        return db.scalar(select(func.count()).select_from(KnowledgeRequest).where(*where)) or 0

    return RequestCounts(
        inbox_pending=_count(KnowledgeRequest.recipient_id == me.id, KnowledgeRequest.status == "pending"),
        outbox_pending=_count(KnowledgeRequest.requester_id == me.id, KnowledgeRequest.status == "pending"),
        accepted=_count(
            or_(KnowledgeRequest.recipient_id == me.id, KnowledgeRequest.requester_id == me.id),
            KnowledgeRequest.status == "accepted",
        ),
    )

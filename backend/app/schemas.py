"""Pydantic request/response models (the public API contract, rendered in /docs)."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal
from zoneinfo import available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ProjectStatus = Literal["active", "completed"]
RequestType = Literal["session", "review"]
RequestStatus = Literal["pending", "accepted", "declined", "completed", "cancelled"]
RequestAction = Literal["accepted", "declined", "completed", "cancelled"]

_TIMEZONES = available_timezones()


class _In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


def _blank_to_none(v):
    return None if isinstance(v, str) and v.strip() == "" else v


# ---------- Skills ----------
class SkillCreate(_In):
    name: str = Field(min_length=1, max_length=80)
    category: str = Field(default="Other", min_length=1, max_length=60)


class SkillOut(BaseModel):
    id: uuid.UUID
    name: str
    category: str
    consultant_count: int = 0


class SkillRef(BaseModel):
    id: uuid.UUID
    name: str
    category: str


class ConsultantSkillUpsert(_In):
    proficiency: int = Field(ge=1, le=5, description="1 Beginner .. 5 Expert")
    years_experience: int = Field(default=0, ge=0, le=50)


class ConsultantSkillOut(BaseModel):
    skill_id: uuid.UUID
    name: str
    category: str
    proficiency: int
    years_experience: int


# ---------- Consultants ----------
class ConsultantUpdate(_In):
    display_name: str = Field(min_length=1, max_length=120)
    title: str | None = Field(default=None, max_length=120)
    timezone: str | None = Field(default=None, max_length=64)
    region: str | None = Field(default=None, max_length=64)
    bio: str | None = Field(default=None, max_length=2000)

    _blank = field_validator("title", "timezone", "region", "bio", mode="before")(_blank_to_none)

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, v: str | None) -> str | None:
        if v is not None and v not in _TIMEZONES:
            raise ValueError("must be an IANA timezone such as 'America/New_York'")
        return v


class ConsultantSummary(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str
    title: str | None
    timezone: str | None
    region: str | None


class ConsultantListItem(ConsultantSummary):
    top_skills: list[str] = []
    active_project_count: int = 0


class MembershipOut(BaseModel):
    project_id: uuid.UUID
    project_name: str
    client_name: str
    status: ProjectStatus
    role: str | None


class ConsultantDetail(ConsultantSummary):
    bio: str | None
    skills: list[ConsultantSkillOut]
    projects: list[MembershipOut]
    created_at: datetime


# ---------- Projects ----------
class _ProjectFields(_In):
    @model_validator(mode="after")
    def _dates(self):
        s, e = getattr(self, "start_date", None), getattr(self, "end_date", None)
        if s and e and e < s:
            raise ValueError("end_date must be on or after start_date")
        return self


class ProjectCreate(_ProjectFields):
    name: str = Field(min_length=1, max_length=150)
    client_name: str = Field(min_length=1, max_length=150)
    industry: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=4000)
    status: ProjectStatus = "active"
    start_date: date | None = None
    end_date: date | None = None
    role: str | None = Field(default=None, max_length=80, description="Your role on the project")
    skill_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)

    _blank = field_validator("industry", "description", "role", mode="before")(_blank_to_none)


class ProjectUpdate(_ProjectFields):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    client_name: str | None = Field(default=None, min_length=1, max_length=150)
    industry: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=4000)
    status: ProjectStatus | None = None
    start_date: date | None = None
    end_date: date | None = None


class ProjectMemberAdd(_In):
    consultant_id: uuid.UUID
    role: str | None = Field(default=None, max_length=80)


class ProjectSkillsSet(_In):
    skill_ids: list[uuid.UUID] = Field(max_length=50)


class ProjectMemberOut(BaseModel):
    consultant: ConsultantSummary
    role: str | None


class ProjectOut(BaseModel):
    id: uuid.UUID
    name: str
    client_name: str
    industry: str | None
    description: str | None
    status: ProjectStatus
    start_date: date | None
    end_date: date | None
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    members: list[ProjectMemberOut]
    skills: list[SkillRef]
    is_member: bool = False


# ---------- Discovery ----------
class MatchedSkill(BaseModel):
    skill_id: uuid.UUID
    name: str
    proficiency: int
    proficiency_label: str
    years_experience: int
    used_on_projects: list[str]


class DiscoveryResult(BaseModel):
    consultant: ConsultantSummary
    score: int
    matched_count: int
    requested_count: int
    matched_skills: list[MatchedSkill]
    reasons: list[str]
    active_projects: list[str]


# ---------- Knowledge requests ----------
class KnowledgeRequestCreate(_In):
    recipient_id: uuid.UUID
    request_type: RequestType
    topic: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=1, max_length=4000)
    skill_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    preferred_timeframe: str | None = Field(default=None, max_length=120)

    _blank = field_validator("preferred_timeframe", mode="before")(_blank_to_none)


class KnowledgeRequestUpdate(_In):
    status: RequestAction
    response_note: str | None = Field(default=None, max_length=2000)

    _blank = field_validator("response_note", mode="before")(_blank_to_none)


class ProjectRef(BaseModel):
    id: uuid.UUID
    name: str


class KnowledgeRequestOut(BaseModel):
    id: uuid.UUID
    requester: ConsultantSummary
    recipient: ConsultantSummary
    skill: SkillRef | None
    project: ProjectRef | None
    request_type: RequestType
    topic: str
    message: str
    preferred_timeframe: str | None
    status: RequestStatus
    response_note: str | None
    created_at: datetime
    updated_at: datetime
    responded_at: datetime | None
    my_role: Literal["requester", "recipient"]
    allowed_actions: list[RequestAction]


class RequestCounts(BaseModel):
    inbox_pending: int
    outbox_pending: int
    accepted: int


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]
    schema_: str = Field(alias="schema")
    detail: str | None = None

    model_config = ConfigDict(populate_by_name=True)

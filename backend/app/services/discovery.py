"""Skill discovery: find peers on other islands who know the skills you need.

Scoring is deliberately simple and explainable (we show the reasons in the UI):

    per matched skill = proficiency * 20            (max 100)
                      + min(years, 10) * 2          (max 20)
                      + 15 if used on a real project (proven in the field)

Results are ranked by how many of the requested skills they cover, then by total score.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import BadRequestError
from ..models import Consultant, ConsultantSkill, Project, ProjectMember, Skill, project_skills
from ..schemas import DiscoveryResult, MatchedSkill
from .mappers import consultant_summary

PROFICIENCY_LABELS = {1: "Beginner", 2: "Working knowledge", 3: "Proficient", 4: "Advanced", 5: "Expert"}
PROJECT_BONUS = 15
MAX_RESULTS = 50


@dataclass
class SkillEvidence:
    skill_id: uuid.UUID
    skill_name: str
    proficiency: int
    years_experience: int
    projects: list[str] = field(default_factory=list)


def score_skill(e: SkillEvidence) -> int:
    return e.proficiency * 20 + min(e.years_experience, 10) * 2 + (PROJECT_BONUS if e.projects else 0)


def explain(e: SkillEvidence) -> str:
    years = f", {e.years_experience} yr{'s' if e.years_experience != 1 else ''}" if e.years_experience else ""
    text = f"{e.skill_name}: {PROFICIENCY_LABELS[e.proficiency]} ({e.proficiency}/5{years})"
    if e.projects:
        text += " - used on " + ", ".join(e.projects[:3])
    return text


def rank(
    evidence_by_consultant: dict[uuid.UUID, list[SkillEvidence]], *, requested: int, match_all: bool
) -> list[tuple[uuid.UUID, int, int]]:
    """Return (consultant_id, score, matched_count) sorted best-first."""
    ranked = []
    for cid, evidence in evidence_by_consultant.items():
        matched = len({e.skill_id for e in evidence})
        if match_all and matched < requested:
            continue
        ranked.append((cid, sum(score_skill(e) for e in evidence), matched))
    ranked.sort(key=lambda r: (-r[2], -r[1]))
    return ranked


def discover(
    db: Session,
    me: Consultant,
    *,
    skill_ids: list[uuid.UUID],
    min_proficiency: int,
    match_all: bool,
    timezone: str | None,
    region: str | None,
) -> list[DiscoveryResult]:
    skill_ids = list(dict.fromkeys(skill_ids))
    if not skill_ids:
        raise BadRequestError("Choose at least one skill to search for")

    stmt = (
        select(ConsultantSkill.consultant_id, ConsultantSkill.skill_id, Skill.name,
               ConsultantSkill.proficiency, ConsultantSkill.years_experience)
        .join(Skill, Skill.id == ConsultantSkill.skill_id)
        .join(Consultant, Consultant.id == ConsultantSkill.consultant_id)
        .where(
            ConsultantSkill.skill_id.in_(skill_ids),
            ConsultantSkill.proficiency >= min_proficiency,
            ConsultantSkill.consultant_id != me.id,
        )
    )
    if timezone:
        stmt = stmt.where(Consultant.timezone == timezone)
    if region:
        stmt = stmt.where(func.lower(Consultant.region) == region.strip().lower())

    evidence: dict[uuid.UUID, list[SkillEvidence]] = defaultdict(list)
    for cid, sid, name, prof, years in db.execute(stmt).all():
        evidence[cid].append(SkillEvidence(sid, name, prof, years))
    if not evidence:
        return []

    # Field evidence: projects where the consultant is a member and the stack includes the skill.
    usage = db.execute(
        select(ProjectMember.consultant_id, project_skills.c.skill_id, Project.name)
        .join(Project, Project.id == ProjectMember.project_id)
        .join(project_skills, project_skills.c.project_id == Project.id)
        .where(ProjectMember.consultant_id.in_(evidence.keys()), project_skills.c.skill_id.in_(skill_ids))
        .order_by(Project.name)
    ).all()
    used: dict[tuple[uuid.UUID, uuid.UUID], list[str]] = defaultdict(list)
    for cid, sid, pname in usage:
        used[(cid, sid)].append(pname)
    for cid, items in evidence.items():
        for e in items:
            e.projects = used.get((cid, e.skill_id), [])

    ranked = rank(evidence, requested=len(skill_ids), match_all=match_all)[:MAX_RESULTS]
    if not ranked:
        return []
    ids = [cid for cid, _, _ in ranked]
    consultants = {c.id: c for c in db.scalars(select(Consultant).where(Consultant.id.in_(ids))).all()}
    active = defaultdict(list)
    for cid, pname in db.execute(
        select(ProjectMember.consultant_id, Project.name)
        .join(Project, Project.id == ProjectMember.project_id)
        .where(ProjectMember.consultant_id.in_(ids), Project.status == "active")
        .order_by(Project.name)
    ).all():
        active[cid].append(pname)

    results = []
    for cid, score, matched in ranked:
        items = sorted(evidence[cid], key=lambda e: -score_skill(e))
        results.append(
            DiscoveryResult(
                consultant=consultant_summary(consultants[cid]),
                score=score,
                matched_count=matched,
                requested_count=len(skill_ids),
                matched_skills=[
                    MatchedSkill(
                        skill_id=e.skill_id,
                        name=e.skill_name,
                        proficiency=e.proficiency,
                        proficiency_label=PROFICIENCY_LABELS[e.proficiency],
                        years_experience=e.years_experience,
                        used_on_projects=e.projects,
                    )
                    for e in items
                ],
                reasons=[explain(e) for e in items],
                active_projects=active.get(cid, []),
            )
        )
    return results

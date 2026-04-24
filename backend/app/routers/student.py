"""Student-facing routes — today's plan, progress, streak."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.services import recap as recap_service
from backend.app.services import scheduler, student
from backend.app.utils.auth_optional import current_identity

router = APIRouter(prefix="/student", tags=["student"])


class PlanConceptOut(BaseModel):
    concept_id: str
    subject: str
    subject_title: str
    chapter: int
    chapter_title: str | None = None
    title: str
    summary: str | None = None
    reason: str


class DailyPlanOut(BaseModel):
    today: dict
    streak: int


class ProgressSubjectOut(BaseModel):
    slug: str
    title: str
    total_concepts: int
    mastered: int
    in_progress: int
    mastery_pct: float


class ProgressOut(BaseModel):
    subjects: list[ProgressSubjectOut]
    streak_days: int
    longest_streak: int


SUBJECT_TITLES = {
    "math": "Math",
    "science": "Science",
    "sst": "Social Studies",
    "english": "English",
    "hindi": "Hindi",
    "cs": "Computer Science",
}


@router.get("/plan", response_model=DailyPlanOut)
async def get_plan(identity: dict = Depends(current_identity)) -> DailyPlanOut:
    plan = await scheduler.build_plan()
    streak = await student.get_streak()

    def _pc(pc):
        if pc is None:
            return None
        return PlanConceptOut(
            concept_id=pc.concept_id,
            subject=pc.subject,
            subject_title=pc.subject_title,
            chapter=pc.chapter,
            chapter_title=pc.chapter_title,
            title=pc.title,
            summary=pc.summary,
            reason=pc.reason,
        ).model_dump()

    return DailyPlanOut(
        today={
            "new": _pc(plan.new),
            "reviews": [_pc(r) for r in plan.reviews],
            "weak_spot": _pc(plan.weak_spot),
        },
        streak=streak.current_days,
    )


@router.get("/progress", response_model=ProgressOut)
async def progress(identity: dict = Depends(current_identity)) -> ProgressOut:
    concepts = await student.list_concepts()
    streak = await student.get_streak()

    per_subject: dict[str, dict[str, int]] = {}
    for c in concepts:
        bucket = per_subject.setdefault(
            c.subject, {"total": 0, "mastered": 0, "in_progress": 0}
        )
        bucket["total"] += 1
        m = await student.get_mastery(student.DEFAULT_STUDENT_ID, c.id)
        if m is None:
            continue
        if m.score >= 0.8:
            bucket["mastered"] += 1
        elif m.attempts > 0:
            bucket["in_progress"] += 1

    out: list[ProgressSubjectOut] = []
    for slug in sorted(SUBJECT_TITLES):
        b = per_subject.get(slug, {"total": 0, "mastered": 0, "in_progress": 0})
        pct = (b["mastered"] / b["total"]) if b["total"] else 0.0
        out.append(
            ProgressSubjectOut(
                slug=slug,
                title=SUBJECT_TITLES[slug],
                total_concepts=b["total"],
                mastered=b["mastered"],
                in_progress=b["in_progress"],
                mastery_pct=round(pct, 3),
            )
        )

    return ProgressOut(
        subjects=out,
        streak_days=streak.current_days,
        longest_streak=streak.longest_days,
    )


@router.post("/activity", response_model=dict)
async def mark_active(identity: dict = Depends(current_identity)) -> dict:
    """Mark today as active (for streak). Called by the frontend on session start."""
    s = await student.mark_active_today()
    return {
        "current_days": s.current_days,
        "longest_days": s.longest_days,
        "last_day": s.last_day,
    }


class RecapOut(BaseModel):
    text: str
    title_hint: str
    generated_on: str
    has_content: bool


@router.get("/recap", response_model=RecapOut)
async def get_recap_endpoint(
    force: bool = False, identity: dict = Depends(current_identity)
) -> RecapOut:
    sid = identity.get("student_id") or student.DEFAULT_STUDENT_ID
    r = await recap_service.get_recap(sid, force=force)
    return RecapOut(
        text=r.text,
        title_hint=r.title_hint,
        generated_on=r.generated_on,
        has_content=r.has_content,
    )


class PreferencesRequest(BaseModel):
    prefs: dict


class PreferencesResponse(BaseModel):
    prefs: dict


@router.get("/preferences", response_model=PreferencesResponse)
async def get_preferences(identity: dict = Depends(current_identity)) -> PreferencesResponse:
    sid = identity.get("student_id") or student.DEFAULT_STUDENT_ID
    s = await student.get_student(sid)
    return PreferencesResponse(prefs=(s.preferences if s else {}) or {})


@router.put("/preferences", response_model=PreferencesResponse)
async def set_preferences(
    req: PreferencesRequest, identity: dict = Depends(current_identity)
) -> PreferencesResponse:
    """Merge the given keys into the student's preferences JSON."""
    sid = identity.get("student_id") or student.DEFAULT_STUDENT_ID
    await student.update_preferences(sid, req.prefs, merge=True)
    s = await student.get_student(sid)
    return PreferencesResponse(prefs=(s.preferences if s else {}) or {})

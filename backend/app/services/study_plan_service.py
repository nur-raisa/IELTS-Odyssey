from datetime import date, timedelta
from typing import Dict, List
from sqlalchemy.orm import Session

from app.models.entities import (
    StudentPerformance,
    StudentProfile,
    StudentProgress,
    StudyPlan,
    StudyPlanActivity,
    StudyPlanTask,
    User,
)
from app.utils.ielts_math import SECTIONS, find_weakest_and_strongest

PROFICIENCY_TO_DIFF = {
    "Beginner": ["Beginner", "Intermediate"],
    "Elementary": ["Beginner", "Intermediate"],
    "Intermediate": ["Intermediate", "Upper-Intermediate"],
    "Upper-Intermediate": ["Upper-Intermediate", "Advanced", "Intermediate"],
    "Advanced": ["Advanced", "Upper-Intermediate"],
}


def _resolve_section_scores(db: Session, user_id: int, profile: StudentProfile) -> Dict[str, float]:
    latest = (
        db.query(StudentPerformance)
        .filter(StudentPerformance.user_id == user_id)
        .order_by(StudentPerformance.test_date.desc(), StudentPerformance.record_id.desc())
        .first()
    )
    if latest:
        return {
            "Listening": float(latest.listening_score),
            "Reading": float(latest.reading_score),
            "Writing": float(latest.writing_score),
            "Speaking": float(latest.speaking_score),
        }
    if profile.previous_attempt and all(
        v is not None
        for v in (profile.prev_listening, profile.prev_reading, profile.prev_writing, profile.prev_speaking)
    ):
        return {
            "Listening": float(profile.prev_listening),
            "Reading": float(profile.prev_reading),
            "Writing": float(profile.prev_writing),
            "Speaking": float(profile.prev_speaking),
        }
    base_map = {
        "Beginner": 5.0,
        "Elementary": 5.5,
        "Intermediate": 6.0,
        "Upper-Intermediate": 6.5,
        "Advanced": 7.5,
    }
    base = base_map.get(profile.current_proficiency, 6.0)
    return {
        "Listening": base,
        "Reading": base,
        "Writing": max(4.5, base - 0.5),
        "Speaking": base,
    }


def generate_personalized_plan(db: Session, user: User) -> StudyPlan:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.user_id).first()
    if not profile:
        profile = StudentProfile(user_id=user.user_id)
        db.add(profile)
        db.flush()

    section_scores = _resolve_section_scores(db, user.user_id, profile)
    targets = {
        "Listening": float(profile.target_listening),
        "Reading": float(profile.target_reading),
        "Writing": float(profile.target_writing),
        "Speaking": float(profile.target_speaking),
    }

    gaps = {sec: max(0.0, targets[sec] - section_scores[sec]) for sec in SECTIONS}
    ordered_by_need = sorted(SECTIONS, key=lambda s: (-gaps[s], section_scores[s]))
    weakest = ordered_by_need[0]
    daily_hours = float(profile.daily_study_hours or 2.0)

    days_to_exam = 28
    if profile.expected_test_date:
        delta = (profile.expected_test_date - date.today()).days
        days_to_exam = max(7, min(60, delta))

    total_tasks = max(6, min(14, int(round(daily_hours * 4))))
    weights = [0.40, 0.25, 0.20, 0.15]
    section_quotas: Dict[str, int] = {}
    allocated = 0
    for idx, sec in enumerate(ordered_by_need):
        count = max(1, int(round(total_tasks * weights[idx])))
        section_quotas[sec] = count
        allocated += count
    while allocated > total_tasks:
        last_sec = ordered_by_need[-1]
        if section_quotas[last_sec] > 1:
            section_quotas[last_sec] -= 1
            allocated -= 1
        else:
            break

    preferred_diffs = PROFICIENCY_TO_DIFF.get(profile.current_proficiency, ["Intermediate", "Upper-Intermediate"])

    db.query(StudyPlan).filter(StudyPlan.user_id == user.user_id, StudyPlan.is_active == True).update(
        {"is_active": False}
    )

    plan = StudyPlan(
        user_id=user.user_id,
        target_band=float(profile.target_overall_band),
        weakest_section=weakest,
        proficiency_level=profile.current_proficiency,
        daily_study_hours=daily_hours,
        exam_date=profile.expected_test_date,
        is_active=True,
    )
    db.add(plan)
    db.flush()

    day_cursor = 0
    step_days = max(1, days_to_exam // max(1, sum(section_quotas.values())))
    for sec in ordered_by_need:
        quota = section_quotas[sec]
        candidates: List[StudyPlanActivity] = (
            db.query(StudyPlanActivity)
            .filter(StudyPlanActivity.section == sec)
            .order_by(StudyPlanActivity.recommended_band_level.asc())
            .all()
        )
        prioritized = sorted(
            candidates,
            key=lambda a: (
                0 if a.difficulty_level in preferred_diffs else 1,
                abs(float(a.recommended_band_level) - targets[sec]),
            ),
        )
        chosen = prioritized[:quota]
        for act in chosen:
            day_cursor += step_days
            due = date.today() + timedelta(days=min(day_cursor, days_to_exam))
            db.add(
                StudyPlanTask(
                    plan_id=plan.plan_id,
                    user_id=user.user_id,
                    activity_id=act.activity_id,
                    section=act.section,
                    title=act.activity_title,
                    description=act.description,
                    estimated_duration=act.estimated_duration,
                    due_date=due,
                    is_completed=False,
                )
            )

    db.add(
        StudentProgress(
            user_id=user.user_id,
            event_type="study_plan_generated",
            section=weakest,
            summary=f"Generated personalized study plan targeting Band {float(profile.target_overall_band):.1f} (priority: {weakest}).",
        )
    )
    db.commit()
    db.refresh(plan)
    return plan

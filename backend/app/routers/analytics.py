from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.database import get_db
from app.models.entities import (
    PracticeAttempt,
    RetentionReminder,
    SiteSetting,
    StudentProgress,
    User,
)
from app.schemas.dto import QuickAttemptRequest, ReminderRequest, SiteSettingsUpdate
from app.services.analytics_service import (
    get_admin_overview,
    get_retention_flags,
    get_student_analytics,
    get_stumble_rate_metrics,
)

router = APIRouter(prefix="/api", tags=["Analytics, Progress & Settings"])


@router.get("/analytics/student/me")
def student_analytics(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_student_analytics(db, current_user.user_id)


@router.get("/analytics/stumble-rate")
def stumble_rate(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    metrics = get_stumble_rate_metrics(db)
    total_answers = sum(m["total_attempts"] for m in metrics)
    return {
        "total_answers_logged": total_answers,
        "hardest_type": metrics[0]["question_type"] if metrics else None,
        "highest_rate": metrics[0]["stumble_rate"] if metrics else 0.0,
        "metrics": metrics,
    }


@router.get("/analytics/retention")
def retention_flags(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "teacher"])),
):
    rows = get_retention_flags(db)
    counts = {
        "Active": sum(1 for r in rows if r["status"] == "Active"),
        "At-Risk": sum(1 for r in rows if r["status"] == "At-Risk"),
        "Dormant": sum(1 for r in rows if r["status"] == "Dormant"),
    }
    return {"counts": counts, "students": rows}


@router.post("/analytics/retention/{student_id}/remind", status_code=status.HTTP_201_CREATED)
def send_retention_reminder(
    student_id: int,
    payload: ReminderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "teacher"])),
):
    student = db.query(User).filter(User.user_id == student_id, User.role == "student").first()
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    existing = (
        db.query(RetentionReminder)
        .filter(RetentionReminder.student_id == student_id, RetentionReminder.is_resolved == False)
        .first()
    )
    if existing:
        return {"reminder_id": existing.reminder_id, "already_sent": True}

    rem = RetentionReminder(
        student_id=student_id,
        admin_id=current_user.user_id,
        message=payload.message.strip(),
        is_resolved=False,
    )
    db.add(rem)
    db.add(
        StudentProgress(
            user_id=student_id,
            event_type="retention_reminder",
            summary=f"Retention reminder sent to {student.full_name}.",
        )
    )
    db.commit()
    db.refresh(rem)
    return {"reminder_id": rem.reminder_id, "already_sent": False}


@router.get("/progress/me")
def my_progress(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    analytics = get_student_analytics(db, current_user.user_id)
    attempts = (
        db.query(PracticeAttempt)
        .filter(PracticeAttempt.user_id == current_user.user_id)
        .order_by(PracticeAttempt.attempted_at.desc())
        .limit(20)
        .all()
    )
    return {
        "retention_status": analytics["retention_status"],
        "days_inactive": analytics["days_inactive"],
        "last_attempt_date": analytics["last_attempt_date"],
        "pending_reminder": analytics["pending_reminder"],
        "attempts": [
            {
                "attempt_id": a.attempt_id,
                "section": a.section,
                "score_label": a.score_label or ("Correct" if a.is_correct else "Logged"),
                "date": a.attempted_at.date().isoformat(),
            }
            for a in attempts
        ],
    }


@router.post("/progress/quick-attempt", status_code=status.HTTP_201_CREATED)
def log_quick_attempt(
    payload: QuickAttemptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    att = PracticeAttempt(
        user_id=current_user.user_id,
        question_id=None,
        section=payload.section,
        submitted_answer="Quick practice session completed",
        is_correct=None,
        score_label=payload.score_label,
    )
    db.add(att)
    db.query(RetentionReminder).filter(
        RetentionReminder.student_id == current_user.user_id,
        RetentionReminder.is_resolved == False,
    ).update({"is_resolved": True})
    db.add(
        StudentProgress(
            user_id=current_user.user_id,
            event_type="quick_attempt",
            section=payload.section,
            summary=f"{current_user.full_name} logged a {payload.section} practice session.",
        )
    )
    db.commit()
    return {"attempt_id": att.attempt_id, "status": "Active"}


@router.get("/analytics/admin-overview")
def admin_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "teacher"])),
):
    return get_admin_overview(db)


@router.get("/settings")
def get_site_settings(db: Session = Depends(get_db)):
    rows = {r.setting_key: r.setting_value for r in db.query(SiteSetting).all()}
    return {
        "site_name": rows.get("site_name", "IELTS Odyssey"),
        "support_email": rows.get("support_email", "support@ieltsodyssey.example"),
        "allow_registration": rows.get("allow_registration", "true").lower() == "true",
    }


@router.put("/settings")
def update_site_settings(
    payload: SiteSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    updates = {
        "site_name": payload.site_name.strip(),
        "support_email": payload.support_email.strip().lower(),
        "allow_registration": "true" if payload.allow_registration else "false",
    }
    for k, v in updates.items():
        row = db.query(SiteSetting).filter(SiteSetting.setting_key == k).first()
        if row:
            row.setting_value = v
        else:
            db.add(SiteSetting(setting_key=k, setting_value=v))
    db.commit()
    return {
        "site_name": updates["site_name"],
        "support_email": updates["support_email"],
        "allow_registration": payload.allow_registration,
    }

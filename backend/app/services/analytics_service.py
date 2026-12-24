from datetime import date, datetime
from typing import Any, Dict, List
from sqlalchemy import func, case
from sqlalchemy.orm import Session

from app.models.entities import (
    MistakeJournal,
    MockTestBooking,
    MockTestSession,
    PracticeAttempt,
    PracticeQuestion,
    Resource,
    ResourceBookmark,
    RetentionReminder,
    StudentPerformance,
    StudentProfile,
    StudentProgress,
    StudyPlanTask,
    User,
    VocabularyBookmark,
)
from app.utils.ielts_math import SECTIONS, calculate_overall_band, find_weakest_and_strongest


def get_student_analytics(db: Session, user_id: int) -> Dict[str, Any]:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    target_overall = float(profile.target_overall_band) if profile else 7.0
    target_sections = {
        "Listening": float(profile.target_listening) if profile else target_overall,
        "Reading": float(profile.target_reading) if profile else target_overall,
        "Writing": float(profile.target_writing) if profile else target_overall,
        "Speaking": float(profile.target_speaking) if profile else target_overall,
    }

    perf_records = (
        db.query(StudentPerformance)
        .filter(StudentPerformance.user_id == user_id)
        .order_by(StudentPerformance.test_date.desc(), StudentPerformance.record_id.desc())
        .all()
    )

    if perf_records:
        latest = perf_records[0]
        section_scores = {
            "Listening": float(latest.listening_score),
            "Reading": float(latest.reading_score),
            "Writing": float(latest.writing_score),
            "Speaking": float(latest.speaking_score),
        }
        current_overall = float(latest.overall_band)
    elif profile and profile.previous_attempt and profile.prev_listening is not None:
        section_scores = {
            "Listening": float(profile.prev_listening or 6.0),
            "Reading": float(profile.prev_reading or 6.0),
            "Writing": float(profile.prev_writing or 5.5),
            "Speaking": float(profile.prev_speaking or 6.0),
        }
        current_overall, _ = calculate_overall_band(
            section_scores["Listening"],
            section_scores["Reading"],
            section_scores["Writing"],
            section_scores["Speaking"],
        )
    else:
        section_scores = {"Listening": 6.0, "Reading": 6.0, "Writing": 5.5, "Speaking": 6.0}
        current_overall = 6.0

    weakest, strongest = find_weakest_and_strongest(section_scores)
    module_gaps = []
    for sec in SECTIONS:
        gap = round(max(0.0, target_sections[sec] - section_scores[sec]), 1)
        module_gaps.append(
            {
                "section": sec,
                "current": section_scores[sec],
                "target": target_sections[sec],
                "gap": gap,
                "percent": min(100, round((section_scores[sec] / 9.0) * 100)),
            }
        )

    priority_gap = sorted(module_gaps, key=lambda x: (-x["gap"], x["current"]))[0]
    progress_percent = min(100, round((current_overall / target_overall) * 100)) if target_overall > 0 else 0

    total_attempts = db.query(func.count(PracticeAttempt.attempt_id)).filter(PracticeAttempt.user_id == user_id).scalar() or 0
    correct_attempts = (
        db.query(func.count(PracticeAttempt.attempt_id))
        .filter(PracticeAttempt.user_id == user_id, PracticeAttempt.is_correct == True)
        .scalar()
        or 0
    )
    objective_attempts = (
        db.query(func.count(PracticeAttempt.attempt_id))
        .filter(PracticeAttempt.user_id == user_id, PracticeAttempt.is_correct.isnot(None))
        .scalar()
        or 0
    )

    unresolved_mistakes = (
        db.query(func.count(MistakeJournal.mistake_id))
        .filter(MistakeJournal.user_id == user_id, MistakeJournal.status == "Unresolved")
        .scalar()
        or 0
    )
    reviewed_mistakes = (
        db.query(func.count(MistakeJournal.mistake_id))
        .filter(MistakeJournal.user_id == user_id, MistakeJournal.status == "Reviewed")
        .scalar()
        or 0
    )

    upcoming_bookings = (
        db.query(MockTestBooking, MockTestSession)
        .join(MockTestSession, MockTestBooking.session_id == MockTestSession.session_id)
        .filter(
            MockTestBooking.user_id == user_id,
            MockTestBooking.booking_status == "Confirmed",
            MockTestSession.test_date >= date.today(),
        )
        .order_by(MockTestSession.test_date.asc(), MockTestSession.start_time.asc())
        .all()
    )
    next_mock = None
    if upcoming_bookings:
        b, s = upcoming_bookings[0]
        next_mock = {
            "booking_id": b.booking_id,
            "session_id": s.session_id,
            "test_name": s.test_name,
            "test_date": s.test_date.isoformat(),
            "start_time": s.start_time,
            "instructor": s.instructor,
        }

    total_mock_bookings = (
        db.query(func.count(MockTestBooking.booking_id))
        .filter(MockTestBooking.user_id == user_id, MockTestBooking.booking_status != "Cancelled")
        .scalar()
        or 0
    )

    last_attempt = (
        db.query(func.max(PracticeAttempt.attempted_at))
        .filter(PracticeAttempt.user_id == user_id)
        .scalar()
    )
    days_inactive = (datetime.utcnow().date() - last_attempt.date()).days if last_attempt else 999
    retention_status = "Dormant" if days_inactive >= 30 else "At-Risk" if days_inactive >= 14 else "Active"

    active_reminder = (
        db.query(RetentionReminder)
        .filter(RetentionReminder.student_id == user_id, RetentionReminder.is_resolved == False)
        .order_by(RetentionReminder.sent_at.desc())
        .first()
    )

    vocab_saved = db.query(func.count(VocabularyBookmark.id)).filter(VocabularyBookmark.user_id == user_id).scalar() or 0
    tasks_total = db.query(func.count(StudyPlanTask.task_id)).filter(StudyPlanTask.user_id == user_id).scalar() or 0
    tasks_done = (
        db.query(func.count(StudyPlanTask.task_id))
        .filter(StudyPlanTask.user_id == user_id, StudyPlanTask.is_completed == True)
        .scalar()
        or 0
    )

    return {
        "current_overall_band": current_overall,
        "target_overall_band": target_overall,
        "overall_gap": round(max(0.0, target_overall - current_overall), 1),
        "progress_percent": progress_percent,
        "section_scores": section_scores,
        "module_gaps": module_gaps,
        "weakest_section": weakest,
        "strongest_section": strongest,
        "priority_section": priority_gap["section"],
        "priority_gap": priority_gap["gap"],
        "practice_total": total_attempts,
        "practice_accuracy": round((correct_attempts / objective_attempts) * 100, 1) if objective_attempts else 0.0,
        "unresolved_mistakes": unresolved_mistakes,
        "reviewed_mistakes": reviewed_mistakes,
        "next_mock": next_mock,
        "mock_bookings_count": total_mock_bookings,
        "days_inactive": days_inactive if last_attempt else None,
        "last_attempt_date": last_attempt.date().isoformat() if last_attempt else None,
        "retention_status": retention_status,
        "pending_reminder": active_reminder.message if active_reminder else None,
        "vocab_saved_count": vocab_saved,
        "tasks_total": tasks_total,
        "tasks_done": tasks_done,
        "performance_history": [
            {
                "record_id": r.record_id,
                "test_date": r.test_date.isoformat(),
                "listening_score": float(r.listening_score),
                "reading_score": float(r.reading_score),
                "writing_score": float(r.writing_score),
                "speaking_score": float(r.speaking_score),
                "overall_band": float(r.overall_band),
                "attempt_number": r.attempt_number,
                "is_synthetic": r.is_synthetic,
            }
            for r in perf_records[:10]
        ],
    }


def get_stumble_rate_metrics(db: Session) -> List[Dict[str, Any]]:
    rows = (
        db.query(
            PracticeQuestion.question_type,
            PracticeQuestion.section,
            func.count(PracticeAttempt.attempt_id).label("total_attempts"),
            func.sum(case((PracticeAttempt.is_correct == False, 1), else_=0)).label("incorrect_count"),
        )
        .join(PracticeAttempt, PracticeQuestion.question_id == PracticeAttempt.question_id)
        .filter(PracticeAttempt.is_correct.isnot(None))
        .group_by(PracticeQuestion.question_type, PracticeQuestion.section)
        .all()
    )
    results = []
    for qt, sec, total, incorrect in rows:
        total_int = int(total or 0)
        inc_int = int(incorrect or 0)
        rate = round((inc_int / total_int) * 100.0, 1) if total_int > 0 else 0.0
        results.append(
            {
                "question_type": qt,
                "section": sec,
                "total_attempts": total_int,
                "incorrect_count": inc_int,
                "stumble_rate": rate,
            }
        )
    results.sort(key=lambda x: (-x["stumble_rate"], -x["total_attempts"]))
    return results


def get_retention_flags(db: Session) -> List[Dict[str, Any]]:
    students = db.query(User).filter(User.role == "student").all()
    last_attempts_map = dict(
        db.query(PracticeAttempt.user_id, func.max(PracticeAttempt.attempted_at))
        .group_by(PracticeAttempt.user_id)
        .all()
    )
    attempt_counts_map = dict(
        db.query(PracticeAttempt.user_id, func.count(PracticeAttempt.attempt_id))
        .group_by(PracticeAttempt.user_id)
        .all()
    )
    reminded_ids = {
        row[0]
        for row in db.query(RetentionReminder.student_id)
        .filter(RetentionReminder.is_resolved == False)
        .all()
    }
    today = datetime.utcnow().date()
    rows = []
    for s in students:
        last_dt = last_attempts_map.get(s.user_id)
        days_inactive = (today - last_dt.date()).days if last_dt else 999
        status = "Dormant" if days_inactive >= 30 else "At-Risk" if days_inactive >= 14 else "Active"
        rows.append(
            {
                "user_id": s.user_id,
                "full_name": s.full_name,
                "email": s.email,
                "last_attempt_date": last_dt.date().isoformat() if last_dt else None,
                "days_inactive": days_inactive if last_dt else None,
                "attempt_count": int(attempt_counts_map.get(s.user_id, 0)),
                "status": status,
                "reminder_sent": s.user_id in reminded_ids,
            }
        )
    rows.sort(key=lambda x: (-(x["days_inactive"] if x["days_inactive"] is not None else 9999), x["full_name"]))
    return rows


def get_admin_overview(db: Session) -> Dict[str, Any]:
    student_count = db.query(func.count(User.user_id)).filter(User.role == "student").scalar() or 0
    teacher_count = db.query(func.count(User.user_id)).filter(User.role == "teacher").scalar() or 0
    admin_count = db.query(func.count(User.user_id)).filter(User.role == "admin").scalar() or 0
    resource_count = db.query(func.count(Resource.resource_id)).scalar() or 0
    question_count = db.query(func.count(PracticeQuestion.question_id)).scalar() or 0
    booking_count = (
        db.query(func.count(MockTestBooking.booking_id))
        .filter(MockTestBooking.booking_status == "Confirmed")
        .scalar()
        or 0
    )

    retention = get_retention_flags(db)
    retention_counts = {
        "Active": sum(1 for r in retention if r["status"] == "Active"),
        "At-Risk": sum(1 for r in retention if r["status"] == "At-Risk"),
        "Dormant": sum(1 for r in retention if r["status"] == "Dormant"),
    }

    res_by_mod_rows = db.query(Resource.category, func.count(Resource.resource_id)).group_by(Resource.category).all()
    resources_by_module = {sec: 0 for sec in SECTIONS}
    for cat, cnt in res_by_mod_rows:
        resources_by_module[cat] = int(cnt)

    avg_row = db.query(
        func.avg(StudentPerformance.listening_score),
        func.avg(StudentPerformance.reading_score),
        func.avg(StudentPerformance.writing_score),
        func.avg(StudentPerformance.speaking_score),
    ).first()
    avg_module_bands = {
        "Listening": round(float(avg_row[0] or 0), 2),
        "Reading": round(float(avg_row[1] or 0), 2),
        "Writing": round(float(avg_row[2] or 0), 2),
        "Speaking": round(float(avg_row[3] or 0), 2),
    }

    total_seats = db.query(func.coalesce(func.sum(MockTestSession.total_seats), 0)).scalar() or 0
    avail_seats = db.query(func.coalesce(func.sum(MockTestSession.available_seats), 0)).scalar() or 0

    recent_events = (
        db.query(StudentProgress, User.full_name)
        .join(User, StudentProgress.user_id == User.user_id)
        .order_by(StudentProgress.created_at.desc())
        .limit(8)
        .all()
    )

    return {
        "counts": {
            "students": int(student_count),
            "teachers": int(teacher_count),
            "admins": int(admin_count),
            "resources": int(resource_count),
            "questions": int(question_count),
            "confirmed_bookings": int(booking_count),
            "flagged_students": retention_counts["At-Risk"] + retention_counts["Dormant"],
        },
        "retention_breakdown": retention_counts,
        "resources_by_module": resources_by_module,
        "avg_module_bands": avg_module_bands,
        "mock_seat_summary": {
            "booked_seats": int(max(0, total_seats - avail_seats)),
            "available_seats": int(avail_seats),
        },
        "recent_activity": [
            {
                "progress_id": ev.progress_id,
                "user_name": uname,
                "event_type": ev.event_type,
                "summary": ev.summary,
                "created_at": ev.created_at.isoformat(),
            }
            for ev, uname in recent_events
        ],
    }

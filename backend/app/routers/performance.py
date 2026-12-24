from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models.entities import MistakeJournal, StudentPerformance, StudentProgress, User
from app.schemas.dto import BandCalculateRequest, MistakeCreate
from app.utils.ielts_math import calculate_overall_band

router = APIRouter(prefix="/api/performance", tags=["Performance & Mistakes"])


@router.get("/me")
def my_performance(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = (
        db.query(StudentPerformance)
        .filter(StudentPerformance.user_id == current_user.user_id)
        .order_by(StudentPerformance.test_date.desc(), StudentPerformance.record_id.desc())
        .all()
    )
    return [
        {
            "record_id": r.record_id,
            "candidate_id": r.candidate_id,
            "listening_score": float(r.listening_score),
            "reading_score": float(r.reading_score),
            "writing_score": float(r.writing_score),
            "speaking_score": float(r.speaking_score),
            "overall_band": float(r.overall_band),
            "test_date": r.test_date.isoformat(),
            "attempt_number": r.attempt_number,
            "is_synthetic": r.is_synthetic,
        }
        for r in rows
    ]


@router.post("/calculate", status_code=status.HTTP_201_CREATED)
def calculate_and_save_band(
    payload: BandCalculateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    overall, raw_avg = calculate_overall_band(
        payload.listening_score,
        payload.reading_score,
        payload.writing_score,
        payload.speaking_score,
    )
    max_attempt = (
        db.query(func.coalesce(func.max(StudentPerformance.attempt_number), 0))
        .filter(StudentPerformance.user_id == current_user.user_id)
        .scalar()
        or 0
    )
    record = StudentPerformance(
        user_id=current_user.user_id,
        candidate_id=f"USR-{current_user.user_id:04d}",
        listening_score=payload.listening_score,
        reading_score=payload.reading_score,
        writing_score=payload.writing_score,
        speaking_score=payload.speaking_score,
        overall_band=overall,
        test_date=payload.test_date or date.today(),
        attempt_number=int(max_attempt) + 1,
        is_synthetic=False,
    )
    db.add(record)
    db.add(
        StudentProgress(
            user_id=current_user.user_id,
            event_type="band_calculated",
            summary=f"Recorded practice band score: Overall {overall:.1f} (L:{payload.listening_score} R:{payload.reading_score} W:{payload.writing_score} S:{payload.speaking_score}).",
        )
    )
    db.commit()
    db.refresh(record)
    return {
        "record_id": record.record_id,
        "raw_average": raw_avg,
        "overall_band": overall,
        "listening_score": float(record.listening_score),
        "reading_score": float(record.reading_score),
        "writing_score": float(record.writing_score),
        "speaking_score": float(record.speaking_score),
        "test_date": record.test_date.isoformat(),
        "attempt_number": record.attempt_number,
    }


@router.get("/mistakes")
def list_mistakes(
    section: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(MistakeJournal).filter(MistakeJournal.user_id == current_user.user_id)
    if section and section != "all":
        q = q.filter(MistakeJournal.section == section)
    if status_filter and status_filter != "all":
        q = q.filter(MistakeJournal.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (MistakeJournal.question_text.ilike(like))
            | (MistakeJournal.category.ilike(like))
            | (MistakeJournal.submitted_answer.ilike(like))
            | (MistakeJournal.correct_answer.ilike(like))
        )
    rows = q.order_by(MistakeJournal.created_at.desc()).all()
    return [
        {
            "mistake_id": m.mistake_id,
            "question_text": m.question_text,
            "section": m.section,
            "submitted_answer": m.submitted_answer,
            "correct_answer": m.correct_answer,
            "category": m.category,
            "status": m.status,
            "created_at": m.created_at.isoformat(),
        }
        for m in rows
    ]


@router.post("/mistakes", status_code=status.HTTP_201_CREATED)
def add_mistake(
    payload: MistakeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    m = MistakeJournal(
        user_id=current_user.user_id,
        question_text=payload.question_text.strip(),
        section=payload.section,
        submitted_answer=payload.submitted_answer.strip(),
        correct_answer=payload.correct_answer.strip(),
        category=payload.category.strip(),
        status="Unresolved",
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return {
        "mistake_id": m.mistake_id,
        "question_text": m.question_text,
        "section": m.section,
        "submitted_answer": m.submitted_answer,
        "correct_answer": m.correct_answer,
        "category": m.category,
        "status": m.status,
        "created_at": m.created_at.isoformat(),
    }


@router.patch("/mistakes/{mistake_id}/toggle")
def toggle_mistake(
    mistake_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    m = (
        db.query(MistakeJournal)
        .filter(MistakeJournal.mistake_id == mistake_id, MistakeJournal.user_id == current_user.user_id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mistake record not found.")
    m.status = "Unresolved" if m.status == "Reviewed" else "Reviewed"
    db.commit()
    return {"mistake_id": m.mistake_id, "status": m.status}


@router.delete("/mistakes/{mistake_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_mistake(
    mistake_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    m = (
        db.query(MistakeJournal)
        .filter(MistakeJournal.mistake_id == mistake_id, MistakeJournal.user_id == current_user.user_id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mistake record not found.")
    db.delete(m)
    db.commit()
    return None

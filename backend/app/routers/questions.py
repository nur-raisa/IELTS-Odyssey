from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.database import get_db
from app.models.entities import (
    MistakeJournal,
    PracticeAttempt,
    PracticeQuestion,
    RetentionReminder,
    StudentProgress,
    User,
)
from app.schemas.dto import QuestionCreate, QuestionSubmitRequest, QuestionUpdate
from app.services.analytics_service import get_stumble_rate_metrics

router = APIRouter(prefix="/api/questions", tags=["Practice Questions"])


def _option_text(q: PracticeQuestion, letter: Optional[str]) -> str:
    if not letter:
        return ""
    mapping = {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d}
    return mapping.get(letter.upper(), letter) or letter


@router.get("")
def list_questions(
    section: Optional[str] = Query(default=None),
    difficulty_level: Optional[str] = Query(default=None),
    question_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(PracticeQuestion)
    if section and section != "All":
        q = q.filter(PracticeQuestion.section == section)
    if difficulty_level and difficulty_level != "All":
        q = q.filter(PracticeQuestion.difficulty_level == difficulty_level)
    if question_type and question_type != "All":
        q = q.filter(PracticeQuestion.question_type == question_type)

    questions = q.order_by(PracticeQuestion.section.asc(), PracticeQuestion.question_id.asc()).all()
    stumble_map = {row["question_type"]: row["stumble_rate"] for row in get_stumble_rate_metrics(db)}

    out = []
    for item in questions:
        options = []
        for code, val in (("A", item.option_a), ("B", item.option_b), ("C", item.option_c), ("D", item.option_d)):
            if val:
                options.append({"code": code, "text": val})
        row = {
            "question_id": item.question_id,
            "section": item.section,
            "topic": item.topic,
            "question_type": item.question_type,
            "question_text": item.question_text,
            "options": options,
            "is_objective": bool(item.correct_answer),
            "difficulty_level": item.difficulty_level,
            "stumble_rate": stumble_map.get(item.question_type, 0.0),
        }
        if current_user.role in ("teacher", "admin"):
            row["correct_answer"] = item.correct_answer
            row["explanation"] = item.explanation
            row["option_a"] = item.option_a
            row["option_b"] = item.option_b
            row["option_c"] = item.option_c
            row["option_d"] = item.option_d
        out.append(row)
    return out


@router.post("/{question_id}/submit")
def submit_answer(
    question_id: int,
    payload: QuestionSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    question = db.query(PracticeQuestion).filter(PracticeQuestion.question_id == question_id).first()
    if not question:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Practice question not found.")

    submitted = payload.submitted_answer.strip()
    is_objective = bool(question.correct_answer)
    is_correct = None
    if is_objective:
        is_correct = submitted.upper() == question.correct_answer.strip().upper()

    attempt = PracticeAttempt(
        user_id=current_user.user_id,
        question_id=question.question_id,
        section=question.section,
        submitted_answer=submitted,
        is_correct=is_correct,
        score_label="1/1" if is_correct else ("0/1" if is_objective else "Submitted"),
    )
    db.add(attempt)

    if is_objective and not is_correct:
        db.add(
            MistakeJournal(
                user_id=current_user.user_id,
                question_id=question.question_id,
                question_text=question.question_text[:390],
                section=question.section,
                submitted_answer=_option_text(question, submitted)[:290],
                correct_answer=_option_text(question, question.correct_answer)[:290],
                category=question.question_type,
                status="Unresolved",
            )
        )

    db.query(RetentionReminder).filter(
        RetentionReminder.student_id == current_user.user_id,
        RetentionReminder.is_resolved == False,
    ).update({"is_resolved": True})

    db.add(
        StudentProgress(
            user_id=current_user.user_id,
            event_type="practice_attempt",
            section=question.section,
            summary=f"Completed {question.section} ({question.question_type}) practice item.",
        )
    )
    db.commit()
    db.refresh(attempt)

    stumble_map = {row["question_type"]: row["stumble_rate"] for row in get_stumble_rate_metrics(db)}
    return {
        "attempt_id": attempt.attempt_id,
        "question_id": question.question_id,
        "section": question.section,
        "question_type": question.question_type,
        "is_objective": is_objective,
        "is_correct": is_correct,
        "submitted_answer": _option_text(question, submitted) if is_objective else submitted,
        "correct_answer": _option_text(question, question.correct_answer) if is_objective else None,
        "explanation": question.explanation,
        "updated_stumble_rate": stumble_map.get(question.question_type, 0.0),
        "logged_to_mistakes": bool(is_objective and not is_correct),
    }


@router.get("/my-results")
def my_results(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = (
        db.query(PracticeAttempt, PracticeQuestion)
        .join(PracticeQuestion, PracticeAttempt.question_id == PracticeQuestion.question_id)
        .filter(PracticeAttempt.user_id == current_user.user_id)
        .order_by(PracticeAttempt.attempted_at.desc())
        .limit(40)
        .all()
    )
    stumble_map = {row["question_type"]: row["stumble_rate"] for row in get_stumble_rate_metrics(db)}
    return [
        {
            "attempt_id": att.attempt_id,
            "question_id": q.question_id,
            "section": q.section,
            "question_type": q.question_type,
            "question_text": q.question_text,
            "submitted_answer": _option_text(q, att.submitted_answer) if q.correct_answer else att.submitted_answer,
            "correct_answer": _option_text(q, q.correct_answer) if q.correct_answer else None,
            "is_correct": att.is_correct,
            "explanation": q.explanation,
            "stumble_rate": stumble_map.get(q.question_type, 0.0),
            "attempted_at": att.attempted_at.isoformat(),
        }
        for att, q in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_question(
    payload: QuestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    q = PracticeQuestion(
        section=payload.section,
        topic=payload.topic.strip(),
        question_type=payload.question_type.strip(),
        question_text=payload.question_text.strip(),
        option_a=payload.option_a.strip() if payload.option_a else None,
        option_b=payload.option_b.strip() if payload.option_b else None,
        option_c=payload.option_c.strip() if payload.option_c else None,
        option_d=payload.option_d.strip() if payload.option_d else None,
        correct_answer=payload.correct_answer.strip().upper() if payload.correct_answer else None,
        difficulty_level=payload.difficulty_level,
        explanation=payload.explanation.strip(),
    )
    db.add(q)
    db.commit()
    db.refresh(q)
    return {"question_id": q.question_id, "section": q.section, "question_type": q.question_type}


@router.put("/{question_id}")
def update_question(
    question_id: int,
    payload: QuestionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    q = db.query(PracticeQuestion).filter(PracticeQuestion.question_id == question_id).first()
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        if isinstance(val, str):
            val = val.strip() or None
            if field == "correct_answer" and val:
                val = val.upper()
        setattr(q, field, val)
    db.commit()
    return {"question_id": q.question_id, "updated": True}


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_question(
    question_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    q = db.query(PracticeQuestion).filter(PracticeQuestion.question_id == question_id).first()
    if not q:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    db.delete(q)
    db.commit()
    return None

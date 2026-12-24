import csv
from datetime import date
from pathlib import Path
from sqlalchemy.orm import Session

from app.models.entities import (
    MockTestSession,
    PracticeQuestion,
    Resource,
    StudentPerformance,
    StudyPlanActivity,
    Vocabulary,
)

DATASETS_DIR = Path(__file__).resolve().parents[2] / "datasets"


def _read_csv(filename: str):
    path = DATASETS_DIR / filename
    with open(path, mode="r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def import_all_datasets(db: Session):
    counts = {}

    # 1. Resources
    for row in _read_csv("ielts_resources.csv"):
        rid = int(row["resource_id"])
        if not db.query(Resource).filter(Resource.resource_id == rid).first():
            db.add(
                Resource(
                    resource_id=rid,
                    title=row["title"].strip(),
                    category=row["category"].strip(),
                    topic=row["topic"].strip(),
                    description=row["description"].strip(),
                    difficulty_level=row["difficulty_level"].strip(),
                    resource_type=row["resource_type"].strip(),
                    resource_url=row["resource_url"].strip(),
                    estimated_duration=int(row["estimated_duration"]),
                    created_at=date.fromisoformat(row["created_at"].strip()),
                )
            )
    db.flush()
    counts["resources"] = db.query(Resource).count()

    # 2. Practice Questions
    for row in _read_csv("ielts_practice_questions.csv"):
        qid = int(row["question_id"])
        if not db.query(PracticeQuestion).filter(PracticeQuestion.question_id == qid).first():
            db.add(
                PracticeQuestion(
                    question_id=qid,
                    section=row["section"].strip(),
                    topic=row["topic"].strip(),
                    question_type=row["question_type"].strip(),
                    question_text=row["question_text"].strip(),
                    option_a=row["option_a"].strip() or None,
                    option_b=row["option_b"].strip() or None,
                    option_c=row["option_c"].strip() or None,
                    option_d=row["option_d"].strip() or None,
                    correct_answer=row["correct_answer"].strip() or None,
                    difficulty_level=row["difficulty_level"].strip(),
                    explanation=row["explanation"].strip(),
                )
            )
    db.flush()
    counts["practice_questions"] = db.query(PracticeQuestion).count()

    # 3. Mock Test Sessions
    for row in _read_csv("mock_test_sessions.csv"):
        sid = int(row["session_id"])
        if not db.query(MockTestSession).filter(MockTestSession.session_id == sid).first():
            db.add(
                MockTestSession(
                    session_id=sid,
                    test_name=row["test_name"].strip(),
                    test_type=row["test_type"].strip(),
                    test_date=date.fromisoformat(row["test_date"].strip()),
                    start_time=row["start_time"].strip(),
                    duration=int(row["duration"]),
                    total_seats=int(row["total_seats"]),
                    available_seats=int(row["available_seats"]),
                    instructor=row["instructor"].strip(),
                    status=row["status"].strip(),
                )
            )
    db.flush()
    counts["mock_test_sessions"] = db.query(MockTestSession).count()

    # 4. Sample Synthetic Performance Records
    for row in _read_csv("ielts_performance.csv"):
        rec_id = int(row["record_id"])
        if not db.query(StudentPerformance).filter(StudentPerformance.record_id == rec_id).first():
            db.add(
                StudentPerformance(
                    record_id=rec_id,
                    user_id=None,
                    candidate_id=row["candidate_id"].strip(),
                    listening_score=float(row["listening_score"]),
                    reading_score=float(row["reading_score"]),
                    writing_score=float(row["writing_score"]),
                    speaking_score=float(row["speaking_score"]),
                    overall_band=float(row["overall_band"]),
                    test_date=date.fromisoformat(row["test_date"].strip()),
                    attempt_number=int(row["attempt_number"]),
                    is_synthetic=True,
                )
            )
    db.flush()
    counts["student_performance_synthetic"] = db.query(StudentPerformance).filter(StudentPerformance.is_synthetic == True).count()

    # 5. Study Plan Activities
    for row in _read_csv("study_plan_activities.csv"):
        aid = int(row["activity_id"])
        if not db.query(StudyPlanActivity).filter(StudyPlanActivity.activity_id == aid).first():
            db.add(
                StudyPlanActivity(
                    activity_id=aid,
                    section=row["section"].strip(),
                    activity_title=row["activity_title"].strip(),
                    description=row["description"].strip(),
                    difficulty_level=row["difficulty_level"].strip(),
                    estimated_duration=int(row["estimated_duration"]),
                    recommended_band_level=float(row["recommended_band_level"]),
                    learning_resource_id=int(row["learning_resource_id"]) if row["learning_resource_id"].strip() else None,
                )
            )
    db.flush()
    counts["study_plan_activities"] = db.query(StudyPlanActivity).count()

    # 6. Vocabulary
    for row in _read_csv("ielts_vocabulary.csv"):
        vid = int(row["vocabulary_id"])
        if not db.query(Vocabulary).filter(Vocabulary.vocabulary_id == vid).first():
            db.add(
                Vocabulary(
                    vocabulary_id=vid,
                    word=row["word"].strip(),
                    meaning=row["meaning"].strip(),
                    example_sentence=row["example_sentence"].strip(),
                    synonym=row["synonym"].strip(),
                    topic=row["topic"].strip(),
                    difficulty_level=row["difficulty_level"].strip(),
                )
            )
    db.commit()
    counts["vocabulary"] = db.query(Vocabulary).count()
    return counts

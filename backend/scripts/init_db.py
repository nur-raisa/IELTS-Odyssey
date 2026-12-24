import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pymysql
from sqlalchemy import text

from app.core.config import get_settings
from app.core.security import hash_password
from app.database import Base, SessionLocal, engine
from app.models.entities import (
    MistakeJournal,
    MockTestBooking,
    MockTestSession,
    PracticeAttempt,
    ResourceBookmark,
    SiteSetting,
    StudentPerformance,
    StudentProfile,
    StudentProgress,
    TeacherProfile,
    User,
    VocabularyBookmark,
)
from app.services.study_plan_service import generate_personalized_plan
from scripts.import_csv import import_all_datasets


def ensure_database_exists():
    settings = get_settings()
    conn = pymysql.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        charset="utf8mb4",
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{settings.DB_NAME}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
            )
        conn.commit()
    finally:
        conn.close()


def create_sql_views():
    views_sql = [
        """
        CREATE OR REPLACE VIEW trending_resources_view AS
        SELECT
            r.resource_id, r.title, r.category, r.topic,
            r.difficulty_level, r.resource_type, r.resource_url, r.estimated_duration,
            COUNT(b.bookmark_id) AS bookmark_count
        FROM resources r
        LEFT JOIN resource_bookmarks b ON r.resource_id = b.resource_id
        GROUP BY
            r.resource_id, r.title, r.category, r.topic,
            r.difficulty_level, r.resource_type, r.resource_url, r.estimated_duration
        ORDER BY bookmark_count DESC, r.resource_id ASC
        """,
        """
        CREATE OR REPLACE VIEW stumble_rate_view AS
        SELECT
            q.question_type, q.section,
            COUNT(pa.attempt_id) AS total_attempts,
            SUM(CASE WHEN pa.is_correct = 0 THEN 1 ELSE 0 END) AS incorrect_count,
            ROUND(
                CASE WHEN COUNT(pa.attempt_id) > 0
                     THEN (SUM(CASE WHEN pa.is_correct = 0 THEN 1 ELSE 0 END) * 100.0) / COUNT(pa.attempt_id)
                     ELSE 0
                END, 1
            ) AS stumble_rate
        FROM practice_questions q
        JOIN practice_attempts pa ON q.question_id = pa.question_id
        WHERE pa.is_correct IS NOT NULL
        GROUP BY q.question_type, q.section
        ORDER BY stumble_rate DESC
        """,
    ]
    with engine.begin() as conn:
        for stmt in views_sql:
            conn.execute(text(stmt))


def seed_demo_activity(db):
    if db.query(User).count() > 0:
        print("Users already seeded; skipping demo account seeding.")
        return

    demo_users = [
        ("Sara Ahmed", "student@demo.com", "student", "student123", "student"),
        ("Mr. Rahman", "teacher@demo.com", "teacher", "teacher123", "teacher"),
        ("Site Admin", "admin@demo.com", "admin", "admin123", "admin"),
        ("Nabil Hasan", "nabil@demo.com", "nabil", "demo123", "student"),
        ("Tania Islam", "tania@demo.com", "tania", "demo123", "student"),
        ("Arif Rahman", "arif@demo.com", "arif", "demo123", "student"),
    ]
    created = {}
    for full_name, email, username, pw, role in demo_users:
        u = User(
            full_name=full_name,
            email=email,
            username=username,
            password_hash=hash_password(pw),
            role=role,
            is_active=True,
        )
        db.add(u)
        db.flush()
        created[username] = u

    # Student profiles
    db.add_all(
        [
            StudentProfile(
                user_id=created["student"].user_id,
                previous_attempt=True,
                prev_listening=7.0,
                prev_reading=6.5,
                prev_writing=6.0,
                prev_speaking=6.5,
                target_overall_band=8.0,
                target_listening=8.0,
                target_reading=8.0,
                target_writing=7.5,
                target_speaking=8.0,
                expected_test_date=date.today() + timedelta(days=45),
                current_proficiency="Upper-Intermediate",
                daily_study_hours=2.5,
            ),
            StudentProfile(
                user_id=created["nabil"].user_id,
                previous_attempt=False,
                target_overall_band=7.0,
                target_listening=7.0,
                target_reading=7.0,
                target_writing=6.5,
                target_speaking=7.0,
                expected_test_date=date.today() + timedelta(days=60),
                current_proficiency="Intermediate",
                daily_study_hours=2.0,
            ),
            StudentProfile(
                user_id=created["tania"].user_id,
                previous_attempt=True,
                prev_listening=7.5,
                prev_reading=7.0,
                prev_writing=6.0,
                prev_speaking=6.5,
                target_overall_band=7.5,
                target_listening=8.0,
                target_reading=7.5,
                target_writing=7.0,
                target_speaking=7.5,
                expected_test_date=date.today() + timedelta(days=30),
                current_proficiency="Upper-Intermediate",
                daily_study_hours=3.0,
            ),
            StudentProfile(
                user_id=created["arif"].user_id,
                previous_attempt=False,
                target_overall_band=7.0,
                target_listening=7.0,
                target_reading=7.0,
                target_writing=6.5,
                target_speaking=6.5,
                expected_test_date=date.today() + timedelta(days=50),
                current_proficiency="Intermediate",
                daily_study_hours=1.5,
            ),
            TeacherProfile(
                user_id=created["teacher"].user_id,
                specialization="Academic Writing & Speaking",
                bio="IELTS instructor with 8 years of exam coaching experience.",
                experience_years=8,
            ),
        ]
    )

    # Site settings
    db.add_all(
        [
            SiteSetting(setting_key="site_name", setting_value="IELTS Odyssey"),
            SiteSetting(setting_key="support_email", setting_value="support@ieltsodyssey.example"),
            SiteSetting(setting_key="allow_registration", setting_value="true"),
        ]
    )

    # Demo bookmarks to populate Trending Resources Leaderboard
    sara, nabil, tania, arif = created["student"], created["nabil"], created["tania"], created["arif"]
    bookmark_pairs = [
        (sara.user_id, 14), (nabil.user_id, 14), (tania.user_id, 14), (arif.user_id, 14),
        (sara.user_id, 8), (nabil.user_id, 8), (tania.user_id, 8),
        (sara.user_id, 1), (nabil.user_id, 1),
        (tania.user_id, 2), (arif.user_id, 2),
        (sara.user_id, 20),
    ]
    for uid, rid in bookmark_pairs:
        db.add(ResourceBookmark(user_id=uid, resource_id=rid))

    # Demo vocabulary bookmarks
    db.add_all(
        [
            VocabularyBookmark(user_id=sara.user_id, vocabulary_id=1, mastery_status="Mastered"),
            VocabularyBookmark(user_id=sara.user_id, vocabulary_id=3, mastery_status="Learning"),
            VocabularyBookmark(user_id=sara.user_id, vocabulary_id=4, mastery_status="Learning"),
        ]
    )

    # Demo performance history linked to demo students
    today = date.today()
    db.add_all(
        [
            StudentPerformance(
                user_id=sara.user_id, candidate_id=f"USR-{sara.user_id:04d}",
                listening_score=7.0, reading_score=6.5, writing_score=6.0, speaking_score=7.0,
                overall_band=6.5, test_date=today - timedelta(days=20), attempt_number=1, is_synthetic=True,
            ),
            StudentPerformance(
                user_id=sara.user_id, candidate_id=f"USR-{sara.user_id:04d}",
                listening_score=7.5, reading_score=7.0, writing_score=6.5, speaking_score=7.0,
                overall_band=7.0, test_date=today - timedelta(days=4), attempt_number=2, is_synthetic=True,
            ),
            StudentPerformance(
                user_id=nabil.user_id, candidate_id=f"USR-{nabil.user_id:04d}",
                listening_score=5.5, reading_score=6.5, writing_score=5.0, speaking_score=5.5,
                overall_band=5.5, test_date=today - timedelta(days=18), attempt_number=1, is_synthetic=True,
            ),
            StudentPerformance(
                user_id=tania.user_id, candidate_id=f"USR-{tania.user_id:04d}",
                listening_score=7.5, reading_score=7.0, writing_score=6.0, speaking_score=6.5,
                overall_band=7.0, test_date=today - timedelta(days=38), attempt_number=1, is_synthetic=True,
            ),
        ]
    )

    # Demo practice attempts with staggered dates so Retention Flags & Stumble Rate work immediately
    now = datetime.utcnow()
    attempts_seed = [
        (sara.user_id, 7, "Reading", "C", False, now - timedelta(days=2)),
        (sara.user_id, 9, "Reading", "B", True, now - timedelta(days=2)),
        (sara.user_id, 2, "Listening", "A", False, now - timedelta(days=3)),
        (sara.user_id, 1, "Listening", "C", True, now - timedelta(days=4)),
        (nabil.user_id, 7, "Reading", "A", False, now - timedelta(days=18)),
        (nabil.user_id, 9, "Reading", "A", False, now - timedelta(days=18)),
        (nabil.user_id, 2, "Listening", "A", False, now - timedelta(days=19)),
        (nabil.user_id, 1, "Listening", "C", True, now - timedelta(days=19)),
        (tania.user_id, 7, "Reading", "B", True, now - timedelta(days=38)),
        (tania.user_id, 2, "Listening", "C", False, now - timedelta(days=38)),
        (tania.user_id, 1, "Listening", "B", False, now - timedelta(days=39)),
        (arif.user_id, 8, "Reading", "A", False, now - timedelta(days=21)),
        (arif.user_id, 2, "Listening", "B", True, now - timedelta(days=21)),
    ]
    for uid, qid, sec, ans, ok, dt in attempts_seed:
        db.add(
            PracticeAttempt(
                user_id=uid,
                question_id=qid,
                section=sec,
                submitted_answer=ans,
                is_correct=ok,
                score_label="1/1" if ok else "0/1",
                attempted_at=dt,
            )
        )

    # Demo mistake journal entries
    db.add_all(
        [
            MistakeJournal(
                user_id=sara.user_id,
                question_id=7,
                question_text="Urban farms eliminated food imports in pilot cities by 2022.",
                section="Reading",
                submitted_answer="Not Given",
                correct_answer="False",
                category="True/False/Not Given",
                status="Unresolved",
            ),
            MistakeJournal(
                user_id=sara.user_id,
                question_id=2,
                question_text="Which facility sits directly to the east of the Library?",
                section="Listening",
                submitted_answer="Student Cafeteria",
                correct_answer="Science Block",
                category="Map Labelling",
                status="Unresolved",
            ),
            MistakeJournal(
                user_id=sara.user_id,
                question_text="Use the correct present perfect tense in Task 2 body paragraph.",
                section="Writing",
                submitted_answer="I have went",
                correct_answer="I have gone",
                category="Grammar",
                status="Reviewed",
            ),
        ]
    )

    # Demo mock booking for Nabil on session 1
    sess1 = db.query(MockTestSession).filter(MockTestSession.session_id == 1).first()
    if sess1 and sess1.available_seats > 0:
        db.add(MockTestBooking(session_id=1, user_id=nabil.user_id, booking_status="Confirmed"))

    db.add_all(
        [
            StudentProgress(user_id=sara.user_id, event_type="practice_attempt", section="Reading", summary="Sara Ahmed completed a Reading practice drill."),
            StudentProgress(user_id=nabil.user_id, event_type="mock_booked", summary="Nabil Hasan booked Academic Full Mock Test #01."),
        ]
    )
    db.commit()

    # Generate initial personalized study plan for Sara
    generate_personalized_plan(db, sara)
    print("Demo users, profiles, bookmarks, attempts, mistakes, and study plan seeded.")


def main():
    print("1. Ensuring MySQL database exists...")
    ensure_database_exists()
    print("2. Creating tables...")
    Base.metadata.create_all(bind=engine)
    print("3. Creating SQL views...")
    create_sql_views()
    db = SessionLocal()
    try:
        print("4. Importing CSV datasets from datasets/...")
        counts = import_all_datasets(db)
        print("   Imported row counts:", counts)
        print("5. Seeding demo accounts and initial activity...")
        seed_demo_activity(db)
    finally:
        db.close()
    print("Database initialization complete!")


if __name__ == "__main__":
    main()

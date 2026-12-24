from datetime import datetime, date
from typing import Optional
from sqlalchemy import (
    Integer, String, Text, Boolean, Date, DateTime, Numeric, ForeignKey,
    UniqueConstraint, Index, Enum
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base

ROLE_ENUM = Enum("student", "teacher", "admin", name="user_role_enum")
SECTION_ENUM = Enum("Listening", "Reading", "Writing", "Speaking", name="section_enum")
DIFFICULTY_ENUM = Enum("Beginner", "Intermediate", "Upper-Intermediate", "Advanced", name="difficulty_enum")
PROFICIENCY_ENUM = Enum("Beginner", "Elementary", "Intermediate", "Upper-Intermediate", "Advanced", name="proficiency_enum")
RESOURCE_TYPE_ENUM = Enum("Video", "PDF", "Article", "Exercise", name="resource_type_enum")
SESSION_STATUS_ENUM = Enum("Scheduled", "Full", "Completed", "Cancelled", name="session_status_enum")
BOOKING_STATUS_ENUM = Enum("Confirmed", "Cancelled", "Completed", name="booking_status_enum")
MISTAKE_STATUS_ENUM = Enum("Unresolved", "Reviewed", name="mistake_status_enum")
MASTERY_ENUM = Enum("Learning", "Mastered", name="mastery_enum")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (Index("idx_users_role_active", "role", "is_active"),)

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(ROLE_ENUM, nullable=False, default="student")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    student_profile: Mapped[Optional["StudentProfile"]] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    teacher_profile: Mapped[Optional["TeacherProfile"]] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    previous_attempt: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    prev_listening: Mapped[Optional[float]] = mapped_column(Numeric(2, 1), nullable=True)
    prev_reading: Mapped[Optional[float]] = mapped_column(Numeric(2, 1), nullable=True)
    prev_writing: Mapped[Optional[float]] = mapped_column(Numeric(2, 1), nullable=True)
    prev_speaking: Mapped[Optional[float]] = mapped_column(Numeric(2, 1), nullable=True)
    target_overall_band: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False, default=7.0)
    target_listening: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False, default=7.0)
    target_reading: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False, default=7.0)
    target_writing: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False, default=6.5)
    target_speaking: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False, default=7.0)
    expected_test_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    current_proficiency: Mapped[str] = mapped_column(PROFICIENCY_ENUM, nullable=False, default="Intermediate")
    daily_study_hours: Mapped[float] = mapped_column(Numeric(3, 1), nullable=False, default=2.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="student_profile")


class TeacherProfile(Base):
    __tablename__ = "teacher_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    specialization: Mapped[str] = mapped_column(String(120), nullable=False, default="General IELTS")
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    experience_years: Mapped[int] = mapped_column(Integer, nullable=False, default=3)

    user: Mapped["User"] = relationship(back_populates="teacher_profile")


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = (
        Index("idx_resources_cat_diff", "category", "difficulty_level"),
        Index("idx_resources_type", "resource_type"),
    )

    resource_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(SECTION_ENUM, nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty_level: Mapped[str] = mapped_column(DIFFICULTY_ENUM, nullable=False, default="Intermediate")
    resource_type: Mapped[str] = mapped_column(RESOURCE_TYPE_ENUM, nullable=False, default="Article")
    resource_url: Mapped[str] = mapped_column(String(500), nullable=False)
    estimated_duration: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    created_at: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)


class ResourceBookmark(Base):
    __tablename__ = "resource_bookmarks"
    __table_args__ = (
        UniqueConstraint("user_id", "resource_id", name="uq_user_resource_bookmark"),
        Index("idx_bookmarks_resource", "resource_id"),
    )

    bookmark_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    resource_id: Mapped[int] = mapped_column(ForeignKey("resources.resource_id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class PracticeQuestion(Base):
    __tablename__ = "practice_questions"
    __table_args__ = (
        Index("idx_questions_section_type", "section", "question_type"),
        Index("idx_questions_difficulty", "difficulty_level"),
    )

    question_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section: Mapped[str] = mapped_column(SECTION_ENUM, nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    question_type: Mapped[str] = mapped_column(String(80), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    option_a: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    option_b: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    option_c: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    option_d: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    correct_answer: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    difficulty_level: Mapped[str] = mapped_column(DIFFICULTY_ENUM, nullable=False, default="Intermediate")
    explanation: Mapped[str] = mapped_column(Text, nullable=False)


class PracticeAttempt(Base):
    __tablename__ = "practice_attempts"
    __table_args__ = (
        Index("idx_attempts_user_date", "user_id", "attempted_at"),
        Index("idx_attempts_question", "question_id"),
    )

    attempt_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[Optional[int]] = mapped_column(ForeignKey("practice_questions.question_id", ondelete="SET NULL"), nullable=True)
    section: Mapped[str] = mapped_column(SECTION_ENUM, nullable=False)
    submitted_answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    score_label: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class MockTestSession(Base):
    __tablename__ = "mock_test_sessions"
    __table_args__ = (Index("idx_mock_sessions_date_status", "test_date", "status"),)

    session_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    test_name: Mapped[str] = mapped_column(String(180), nullable=False)
    test_type: Mapped[str] = mapped_column(String(60), nullable=False)
    test_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[str] = mapped_column(String(16), nullable=False)
    duration: Mapped[int] = mapped_column(Integer, nullable=False, default=165)
    total_seats: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    available_seats: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    instructor: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(SESSION_STATUS_ENUM, nullable=False, default="Scheduled")


class MockTestBooking(Base):
    __tablename__ = "mock_test_bookings"
    __table_args__ = (
        UniqueConstraint("session_id", "user_id", name="uq_booking_session_user"),
        Index("idx_bookings_user_status", "user_id", "booking_status"),
    )

    booking_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("mock_test_sessions.session_id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    booking_status: Mapped[str] = mapped_column(BOOKING_STATUS_ENUM, nullable=False, default="Confirmed")
    booked_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class StudentPerformance(Base):
    __tablename__ = "student_performance"
    __table_args__ = (
        Index("idx_perf_user_date", "user_id", "test_date"),
        Index("idx_perf_candidate", "candidate_id"),
    )

    record_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=True)
    candidate_id: Mapped[str] = mapped_column(String(40), nullable=False)
    listening_score: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    reading_score: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    writing_score: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    speaking_score: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    overall_band: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    test_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class MistakeJournal(Base):
    __tablename__ = "mistake_journal"
    __table_args__ = (Index("idx_mistakes_user_status", "user_id", "status"),)

    mistake_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[Optional[int]] = mapped_column(ForeignKey("practice_questions.question_id", ondelete="SET NULL"), nullable=True)
    question_text: Mapped[str] = mapped_column(String(400), nullable=False)
    section: Mapped[str] = mapped_column(SECTION_ENUM, nullable=False)
    submitted_answer: Mapped[str] = mapped_column(String(300), nullable=False)
    correct_answer: Mapped[str] = mapped_column(String(300), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(MISTAKE_STATUS_ENUM, nullable=False, default="Unresolved")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class StudyPlanActivity(Base):
    __tablename__ = "study_plan_activities"
    __table_args__ = (Index("idx_activities_section_diff", "section", "difficulty_level"),)

    activity_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section: Mapped[str] = mapped_column(SECTION_ENUM, nullable=False)
    activity_title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty_level: Mapped[str] = mapped_column(DIFFICULTY_ENUM, nullable=False, default="Intermediate")
    estimated_duration: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    recommended_band_level: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False, default=6.5)
    learning_resource_id: Mapped[Optional[int]] = mapped_column(ForeignKey("resources.resource_id", ondelete="SET NULL"), nullable=True)


class StudyPlan(Base):
    __tablename__ = "study_plans"
    __table_args__ = (Index("idx_plans_user_active", "user_id", "is_active"),)

    plan_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    target_band: Mapped[float] = mapped_column(Numeric(2, 1), nullable=False)
    weakest_section: Mapped[str] = mapped_column(SECTION_ENUM, nullable=False)
    proficiency_level: Mapped[str] = mapped_column(String(40), nullable=False)
    daily_study_hours: Mapped[float] = mapped_column(Numeric(3, 1), nullable=False)
    exam_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class StudyPlanTask(Base):
    __tablename__ = "study_plan_tasks"
    __table_args__ = (Index("idx_tasks_user_completed", "user_id", "is_completed"),)

    task_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[Optional[int]] = mapped_column(ForeignKey("study_plans.plan_id", ondelete="CASCADE"), nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    activity_id: Mapped[Optional[int]] = mapped_column(ForeignKey("study_plan_activities.activity_id", ondelete="SET NULL"), nullable=True)
    section: Mapped[str] = mapped_column(SECTION_ENUM, nullable=False)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    estimated_duration: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Vocabulary(Base):
    __tablename__ = "vocabulary"
    __table_args__ = (Index("idx_vocab_topic_diff", "topic", "difficulty_level"),)

    vocabulary_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    word: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    meaning: Mapped[str] = mapped_column(Text, nullable=False)
    example_sentence: Mapped[str] = mapped_column(Text, nullable=False)
    synonym: Mapped[str] = mapped_column(String(120), nullable=False)
    topic: Mapped[str] = mapped_column(String(100), nullable=False)
    difficulty_level: Mapped[str] = mapped_column(DIFFICULTY_ENUM, nullable=False, default="Intermediate")


class VocabularyBookmark(Base):
    __tablename__ = "vocabulary_bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "vocabulary_id", name="uq_user_vocab"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    vocabulary_id: Mapped[int] = mapped_column(ForeignKey("vocabulary.vocabulary_id", ondelete="CASCADE"), nullable=False)
    mastery_status: Mapped[str] = mapped_column(MASTERY_ENUM, nullable=False, default="Learning")
    saved_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class RetentionReminder(Base):
    __tablename__ = "retention_reminders"
    __table_args__ = (Index("idx_reminders_student_resolved", "student_id", "is_resolved"),)

    reminder_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    admin_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)
    message: Mapped[str] = mapped_column(String(300), nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class StudentProgress(Base):
    __tablename__ = "student_progress"
    __table_args__ = (Index("idx_progress_user_date", "user_id", "created_at"),)

    progress_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    section: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    summary: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)


class SiteSetting(Base):
    __tablename__ = "site_settings"

    setting_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    setting_value: Mapped[str] = mapped_column(String(255), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

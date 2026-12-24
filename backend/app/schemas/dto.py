from datetime import date, datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from app.utils.ielts_math import validate_band_increment

SectionType = Literal["Listening", "Reading", "Writing", "Speaking"]
DifficultyType = Literal["Beginner", "Intermediate", "Upper-Intermediate", "Advanced"]
ProficiencyType = Literal["Beginner", "Elementary", "Intermediate", "Upper-Intermediate", "Advanced"]
ResourceKind = Literal["Video", "PDF", "Article", "Exercise"]
RoleType = Literal["student", "teacher", "admin"]


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class UserSummary(BaseModel):
    user_id: int
    full_name: str
    email: str
    username: str
    role: RoleType
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class AdminUserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    role: RoleType = "student"
    password: str = Field(default="demo123", min_length=6, max_length=128)


class AdminUserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    role: Optional[RoleType] = None
    is_active: Optional[bool] = None


class StudentProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    previous_attempt: Optional[bool] = None
    prev_listening: Optional[float] = None
    prev_reading: Optional[float] = None
    prev_writing: Optional[float] = None
    prev_speaking: Optional[float] = None
    target_overall_band: Optional[float] = None
    target_listening: Optional[float] = None
    target_reading: Optional[float] = None
    target_writing: Optional[float] = None
    target_speaking: Optional[float] = None
    expected_test_date: Optional[date] = None
    current_proficiency: Optional[ProficiencyType] = None
    daily_study_hours: Optional[float] = Field(default=None, ge=0.5, le=12.0)
    specialization: Optional[str] = Field(default=None, max_length=120)
    bio: Optional[str] = None
    experience_years: Optional[int] = Field(default=None, ge=0, le=50)

    @field_validator(
        "prev_listening", "prev_reading", "prev_writing", "prev_speaking",
        "target_overall_band", "target_listening", "target_reading", "target_writing", "target_speaking"
    )
    @classmethod
    def check_band(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not validate_band_increment(v):
            raise ValueError("Band score must be between 0.0 and 9.0 in 0.5 increments.")
        return v


class ResourceCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    category: SectionType
    topic: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=5)
    difficulty_level: DifficultyType = "Intermediate"
    resource_type: ResourceKind = "Article"
    resource_url: str = Field(..., min_length=5, max_length=500)
    estimated_duration: int = Field(default=20, ge=1, le=300)


class ResourceUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    category: Optional[SectionType] = None
    topic: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, min_length=5)
    difficulty_level: Optional[DifficultyType] = None
    resource_type: Optional[ResourceKind] = None
    resource_url: Optional[str] = Field(default=None, min_length=5, max_length=500)
    estimated_duration: Optional[int] = Field(default=None, ge=1, le=300)


class QuestionCreate(BaseModel):
    section: SectionType
    topic: str = Field(..., min_length=2, max_length=120)
    question_type: str = Field(..., min_length=2, max_length=80)
    question_text: str = Field(..., min_length=5)
    option_a: Optional[str] = None
    option_b: Optional[str] = None
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    correct_answer: Optional[str] = None
    difficulty_level: DifficultyType = "Intermediate"
    explanation: str = Field(..., min_length=3)


class QuestionUpdate(BaseModel):
    section: Optional[SectionType] = None
    topic: Optional[str] = None
    question_type: Optional[str] = None
    question_text: Optional[str] = None
    option_a: Optional[str] = None
    option_b: Optional[str] = None
    option_c: Optional[str] = None
    option_d: Optional[str] = None
    correct_answer: Optional[str] = None
    difficulty_level: Optional[DifficultyType] = None
    explanation: Optional[str] = None


class QuestionSubmitRequest(BaseModel):
    submitted_answer: str = Field(..., min_length=1, max_length=4000)


class MockSessionCreate(BaseModel):
    test_name: str = Field(..., min_length=3, max_length=180)
    test_type: str = Field(default="Academic", min_length=2, max_length=60)
    test_date: date
    start_time: str = Field(..., min_length=3, max_length=16)
    duration: int = Field(default=165, ge=15, le=240)
    total_seats: int = Field(default=20, ge=1, le=500)
    instructor: str = Field(..., min_length=2, max_length=120)
    status: Literal["Scheduled", "Full", "Completed", "Cancelled"] = "Scheduled"


class MockSessionUpdate(BaseModel):
    test_name: Optional[str] = None
    test_type: Optional[str] = None
    test_date: Optional[date] = None
    start_time: Optional[str] = None
    duration: Optional[int] = Field(default=None, ge=15, le=240)
    total_seats: Optional[int] = Field(default=None, ge=1, le=500)
    instructor: Optional[str] = None
    status: Optional[Literal["Scheduled", "Full", "Completed", "Cancelled"]] = None


class BandCalculateRequest(BaseModel):
    listening_score: float
    reading_score: float
    writing_score: float
    speaking_score: float
    test_date: Optional[date] = None

    @field_validator("listening_score", "reading_score", "writing_score", "speaking_score")
    @classmethod
    def check_band(cls, v: float) -> float:
        if not validate_band_increment(v):
            raise ValueError("Each section score must be between 0.0 and 9.0 in 0.5 increments.")
        return v


class MistakeCreate(BaseModel):
    question_text: str = Field(..., min_length=3, max_length=400)
    section: SectionType
    submitted_answer: str = Field(..., min_length=1, max_length=300)
    correct_answer: str = Field(..., min_length=1, max_length=300)
    category: str = Field(..., min_length=2, max_length=100)


class StudyTaskCreate(BaseModel):
    section: SectionType
    title: str = Field(..., min_length=2, max_length=220)
    description: Optional[str] = None
    estimated_duration: int = Field(default=30, ge=5, le=240)
    due_date: Optional[date] = None


class VocabularyMasteryUpdate(BaseModel):
    mastery_status: Literal["Learning", "Mastered"]


class QuickAttemptRequest(BaseModel):
    section: SectionType
    score_label: str = Field(default="8/10", max_length=20)


class ReminderRequest(BaseModel):
    message: str = Field(
        default="You have not logged a recent IELTS practice session. Complete a short drill today to stay on track.",
        min_length=5,
        max_length=300,
    )


class SiteSettingsUpdate(BaseModel):
    site_name: str = Field(..., min_length=2, max_length=120)
    support_email: EmailStr
    allow_registration: bool

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models.entities import StudentProfile, TeacherProfile, User
from app.schemas.dto import StudentProfileUpdate

router = APIRouter(prefix="/api/profiles", tags=["Profiles"])


def _serialize_profile(user: User, db: Session):
    data = {
        "user_id": user.user_id,
        "full_name": user.full_name,
        "email": user.email,
        "username": user.username,
        "role": user.role,
    }
    if user.role == "student":
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == user.user_id).first()
        if not prof:
            prof = StudentProfile(user_id=user.user_id)
            db.add(prof)
            db.commit()
            db.refresh(prof)
        data.update(
            {
                "previous_attempt": prof.previous_attempt,
                "prev_listening": float(prof.prev_listening) if prof.prev_listening is not None else None,
                "prev_reading": float(prof.prev_reading) if prof.prev_reading is not None else None,
                "prev_writing": float(prof.prev_writing) if prof.prev_writing is not None else None,
                "prev_speaking": float(prof.prev_speaking) if prof.prev_speaking is not None else None,
                "target_overall_band": float(prof.target_overall_band),
                "target_listening": float(prof.target_listening),
                "target_reading": float(prof.target_reading),
                "target_writing": float(prof.target_writing),
                "target_speaking": float(prof.target_speaking),
                "expected_test_date": prof.expected_test_date.isoformat() if prof.expected_test_date else None,
                "current_proficiency": prof.current_proficiency,
                "daily_study_hours": float(prof.daily_study_hours),
            }
        )
    elif user.role == "teacher":
        tprof = db.query(TeacherProfile).filter(TeacherProfile.user_id == user.user_id).first()
        if not tprof:
            tprof = TeacherProfile(user_id=user.user_id)
            db.add(tprof)
            db.commit()
            db.refresh(tprof)
        data.update(
            {
                "specialization": tprof.specialization,
                "bio": tprof.bio,
                "experience_years": tprof.experience_years,
            }
        )
    return data


@router.get("/me")
def get_my_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_profile(current_user, db)


@router.put("/me")
def update_my_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.email is not None:
        email_norm = payload.email.strip().lower()
        dup = db.query(User).filter(User.email == email_norm, User.user_id != current_user.user_id).first()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already in use.")
        current_user.email = email_norm

    if current_user.role == "student":
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.user_id).first()
        if not prof:
            prof = StudentProfile(user_id=current_user.user_id)
            db.add(prof)
        for field in (
            "previous_attempt",
            "prev_listening",
            "prev_reading",
            "prev_writing",
            "prev_speaking",
            "target_overall_band",
            "target_listening",
            "target_reading",
            "target_writing",
            "target_speaking",
            "expected_test_date",
            "current_proficiency",
            "daily_study_hours",
        ):
            val = getattr(payload, field)
            if val is not None:
                setattr(prof, field, val)
    elif current_user.role == "teacher":
        tprof = db.query(TeacherProfile).filter(TeacherProfile.user_id == current_user.user_id).first()
        if not tprof:
            tprof = TeacherProfile(user_id=current_user.user_id)
            db.add(tprof)
        for field in ("specialization", "bio", "experience_years"):
            val = getattr(payload, field)
            if val is not None:
                setattr(tprof, field, val)

    db.commit()
    db.refresh(current_user)
    return _serialize_profile(current_user, db)

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import hash_password, require_roles
from app.database import get_db
from app.models.entities import StudentPerformance, StudentProfile, StudentProgress, TeacherProfile, User
from app.schemas.dto import AdminUserCreate, AdminUserUpdate

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("")
def list_users(
    role: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "teacher"])),
):
    q = db.query(User)
    if current_user.role == "teacher":
        q = q.filter(User.role == "student")
    elif role:
        q = q.filter(User.role == role)
    users = q.order_by(User.user_id.asc()).all()

    results = []
    for u in users:
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == u.user_id).first() if u.role == "student" else None
        latest_perf = (
            db.query(StudentPerformance)
            .filter(StudentPerformance.user_id == u.user_id)
            .order_by(StudentPerformance.test_date.desc(), StudentPerformance.record_id.desc())
            .first()
            if u.role == "student"
            else None
        )
        section_bands = (
            {
                "Listening": float(latest_perf.listening_score),
                "Reading": float(latest_perf.reading_score),
                "Writing": float(latest_perf.writing_score),
                "Speaking": float(latest_perf.speaking_score),
            }
            if latest_perf
            else {"Listening": 6.0, "Reading": 6.0, "Writing": 5.5, "Speaking": 6.0}
        )
        results.append(
            {
                "user_id": u.user_id,
                "full_name": u.full_name,
                "email": u.email,
                "username": u.username,
                "role": u.role,
                "is_active": u.is_active,
                "target_overall_band": float(prof.target_overall_band) if prof else None,
                "current_proficiency": prof.current_proficiency if prof else None,
                "overall_band": float(latest_perf.overall_band) if latest_perf else (6.0 if u.role == "student" else None),
                "section_bands": section_bands if u.role == "student" else None,
            }
        )
    return results


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    email_norm = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already in use.")

    base_username = email_norm.split("@")[0][:60]
    username = base_username
    suffix = 1
    while db.query(User).filter(User.username == username).first():
        username = f"{base_username}{suffix}"
        suffix += 1

    user = User(
        full_name=payload.full_name.strip(),
        email=email_norm,
        username=username,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.flush()

    if user.role == "student":
        db.add(StudentProfile(user_id=user.user_id))
    elif user.role == "teacher":
        db.add(TeacherProfile(user_id=user.user_id))

    db.add(
        StudentProgress(
            user_id=current_user.user_id,
            event_type="admin_user_created",
            summary=f"Created {user.role} account for {user.full_name}.",
        )
    )
    db.commit()
    db.refresh(user)
    return {"user_id": user.user_id, "full_name": user.full_name, "email": user.email, "role": user.role, "is_active": user.is_active}


@router.put("/{user_id}")
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if payload.email is not None:
        email_norm = payload.email.strip().lower()
        dup = db.query(User).filter(User.email == email_norm, User.user_id != user_id).first()
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already in use.")
        user.email = email_norm
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        if user_id == current_user.user_id and not payload.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot deactivate your own account.")
        user.is_active = payload.is_active

    db.commit()
    db.refresh(user)
    return {"user_id": user.user_id, "full_name": user.full_name, "email": user.email, "role": user.role, "is_active": user.is_active}


@router.patch("/{user_id}/toggle-active")
def toggle_active(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    if user_id == current_user.user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot deactivate your own account.")
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.is_active = not user.is_active
    db.commit()
    return {"user_id": user.user_id, "is_active": user.is_active}


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    if user_id == current_user.user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot delete your own account.")
    user = db.query(User).filter(User.user_id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    db.delete(user)
    db.commit()
    return None

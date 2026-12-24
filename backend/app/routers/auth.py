from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models.entities import SiteSetting, StudentProfile, StudentProgress, User
from app.schemas.dto import LoginRequest, RegisterRequest, TokenResponse, UserSummary

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_student(payload: RegisterRequest, db: Session = Depends(get_db)):
    reg_setting = db.query(SiteSetting).filter(SiteSetting.setting_key == "allow_registration").first()
    if reg_setting and reg_setting.setting_value.lower() == "false":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="New student registrations are currently disabled.")

    email_norm = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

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
        role="student",
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(StudentProfile(user_id=user.user_id))
    db.add(
        StudentProgress(
            user_id=user.user_id,
            event_type="registration",
            summary=f"New student account registered ({user.full_name}).",
        )
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.user_id, user.role)
    return TokenResponse(access_token=token, user=UserSummary.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    ident = payload.identifier.strip().lower()
    user = db.query(User).filter(or_(User.email == ident, User.username == ident)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email/username or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated. Contact administrator.")

    token = create_access_token(user.user_id, user.role)
    return TokenResponse(access_token=token, user=UserSummary.model_validate(user))


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user)):
    return {"message": f"Logged out {current_user.full_name}."}


@router.get("/me", response_model=UserSummary)
def me(current_user: User = Depends(get_current_user)):
    return UserSummary.model_validate(current_user)

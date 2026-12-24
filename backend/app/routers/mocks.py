from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.database import get_db
from app.models.entities import MockTestBooking, MockTestSession, StudentProgress, User
from app.schemas.dto import MockSessionCreate, MockSessionUpdate

router = APIRouter(prefix="/api/mocks", tags=["Mock Tests & Bookings"])


@router.get("/sessions")
def list_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    sessions = db.query(MockTestSession).order_by(MockTestSession.test_date.asc(), MockTestSession.start_time.asc()).all()
    my_bookings = {
        b.session_id: b
        for b in db.query(MockTestBooking)
        .filter(MockTestBooking.user_id == current_user.user_id, MockTestBooking.booking_status == "Confirmed")
        .all()
    }
    return [
        {
            "session_id": s.session_id,
            "test_name": s.test_name,
            "test_type": s.test_type,
            "test_date": s.test_date.isoformat(),
            "start_time": s.start_time,
            "duration": s.duration,
            "total_seats": s.total_seats,
            "available_seats": s.available_seats,
            "instructor": s.instructor,
            "status": s.status,
            "is_booked_by_me": s.session_id in my_bookings,
            "my_booking_id": my_bookings[s.session_id].booking_id if s.session_id in my_bookings else None,
        }
        for s in sessions
    ]


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    payload: MockSessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    session = MockTestSession(
        test_name=payload.test_name.strip(),
        test_type=payload.test_type.strip(),
        test_date=payload.test_date,
        start_time=payload.start_time.strip(),
        duration=payload.duration,
        total_seats=payload.total_seats,
        available_seats=payload.total_seats,
        instructor=payload.instructor.strip(),
        status=payload.status,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"session_id": session.session_id, "test_name": session.test_name}


@router.put("/sessions/{session_id}")
def update_session(
    session_id: int,
    payload: MockSessionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    session = db.query(MockTestSession).filter(MockTestSession.session_id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mock test session not found.")

    booked_seats = session.total_seats - session.available_seats
    data = payload.model_dump(exclude_unset=True)
    if "total_seats" in data:
        if data["total_seats"] < booked_seats:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Total seats cannot be lower than already booked seats ({booked_seats}).",
            )
        session.available_seats = data["total_seats"] - booked_seats
    for field, val in data.items():
        setattr(session, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    return {"session_id": session.session_id, "updated": True}


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    session = db.query(MockTestSession).filter(MockTestSession.session_id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mock test session not found.")
    db.delete(session)
    db.commit()
    return None


@router.post("/sessions/{session_id}/book", status_code=status.HTTP_201_CREATED)
def book_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["student"])),
):
    try:
        session = (
            db.query(MockTestSession)
            .filter(MockTestSession.session_id == session_id)
            .with_for_update()
            .first()
        )
        if not session:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mock test session not found.")
        if session.status != "Scheduled":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Session is not open for booking ({session.status}).")
        if session.available_seats <= 0:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No seats available for this session.")

        existing = (
            db.query(MockTestBooking)
            .filter(MockTestBooking.session_id == session_id, MockTestBooking.user_id == current_user.user_id)
            .first()
        )
        if existing and existing.booking_status == "Confirmed":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You have already booked this mock test session.")

        if existing:
            existing.booking_status = "Confirmed"
            existing.booked_at = datetime.utcnow()
            existing.cancelled_at = None
            booking = existing
        else:
            booking = MockTestBooking(
                session_id=session_id,
                user_id=current_user.user_id,
                booking_status="Confirmed",
            )
            db.add(booking)

        session.available_seats -= 1
        if session.available_seats == 0:
            session.status = "Full"

        db.add(
            StudentProgress(
                user_id=current_user.user_id,
                event_type="mock_booked",
                summary=f"Booked mock session: {session.test_name} on {session.test_date.isoformat()}.",
            )
        )
        db.commit()
        db.refresh(booking)
        return {
            "booking_id": booking.booking_id,
            "session_id": session.session_id,
            "available_seats": session.available_seats,
            "booking_status": booking.booking_status,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not complete booking transaction.")


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        booking = db.query(MockTestBooking).filter(MockTestBooking.booking_id == booking_id).with_for_update().first()
        if not booking:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        if current_user.role == "student" and booking.user_id != current_user.user_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only cancel your own bookings.")
        if booking.booking_status != "Confirmed":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Booking is already cancelled or completed.")

        session = (
            db.query(MockTestSession)
            .filter(MockTestSession.session_id == booking.session_id)
            .with_for_update()
            .first()
        )
        booking.booking_status = "Cancelled"
        booking.cancelled_at = datetime.utcnow()

        if session:
            session.available_seats = min(session.total_seats, session.available_seats + 1)
            if session.status == "Full" and session.available_seats > 0:
                session.status = "Scheduled"

        db.commit()
        return {"booking_id": booking.booking_id, "booking_status": "Cancelled"}
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not cancel booking.")


@router.get("/bookings/me")
def my_bookings(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = (
        db.query(MockTestBooking, MockTestSession)
        .join(MockTestSession, MockTestBooking.session_id == MockTestSession.session_id)
        .filter(MockTestBooking.user_id == current_user.user_id)
        .order_by(MockTestSession.test_date.desc(), MockTestBooking.booked_at.desc())
        .all()
    )
    today = date.today()
    upcoming, previous = [], []
    for b, s in rows:
        item = {
            "booking_id": b.booking_id,
            "session_id": s.session_id,
            "test_name": s.test_name,
            "test_type": s.test_type,
            "test_date": s.test_date.isoformat(),
            "start_time": s.start_time,
            "duration": s.duration,
            "instructor": s.instructor,
            "booking_status": b.booking_status,
            "booked_at": b.booked_at.isoformat(),
        }
        if b.booking_status == "Confirmed" and s.test_date >= today:
            upcoming.append(item)
        else:
            previous.append(item)
    return {"upcoming": upcoming, "previous": previous}


@router.get("/bookings")
def all_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    rows = (
        db.query(MockTestBooking, MockTestSession, User)
        .join(MockTestSession, MockTestBooking.session_id == MockTestSession.session_id)
        .join(User, MockTestBooking.user_id == User.user_id)
        .order_by(MockTestBooking.booked_at.desc())
        .all()
    )
    return [
        {
            "booking_id": b.booking_id,
            "session_id": s.session_id,
            "test_name": s.test_name,
            "test_date": s.test_date.isoformat(),
            "start_time": s.start_time,
            "student_name": u.full_name,
            "student_email": u.email,
            "booking_status": b.booking_status,
            "booked_at": b.booked_at.isoformat(),
        }
        for b, s, u in rows
    ]

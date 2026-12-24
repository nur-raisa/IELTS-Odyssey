from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.database import get_db
from app.models.entities import Resource, ResourceBookmark, StudentProgress, User
from app.schemas.dto import ResourceCreate, ResourceUpdate

router = APIRouter(prefix="/api/resources", tags=["Resources"])


def _bookmark_counts(db: Session):
    return dict(
        db.query(ResourceBookmark.resource_id, func.count(ResourceBookmark.bookmark_id))
        .group_by(ResourceBookmark.resource_id)
        .all()
    )


def _user_bookmarked_ids(db: Session, user_id: int):
    return {
        row[0]
        for row in db.query(ResourceBookmark.resource_id)
        .filter(ResourceBookmark.user_id == user_id)
        .all()
    }


def _serialize_resource(r: Resource, counts: dict, my_ids: set):
    return {
        "resource_id": r.resource_id,
        "title": r.title,
        "category": r.category,
        "topic": r.topic,
        "description": r.description,
        "difficulty_level": r.difficulty_level,
        "resource_type": r.resource_type,
        "resource_url": r.resource_url,
        "estimated_duration": r.estimated_duration,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "bookmark_count": int(counts.get(r.resource_id, 0)),
        "is_bookmarked": r.resource_id in my_ids,
    }


@router.get("")
def list_resources(
    category: Optional[str] = Query(default=None),
    topic: Optional[str] = Query(default=None),
    difficulty_level: Optional[str] = Query(default=None),
    resource_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Resource)
    if category and category != "All":
        q = q.filter(Resource.category == category)
    if topic and topic != "All":
        q = q.filter(Resource.topic.ilike(f"%{topic}%"))
    if difficulty_level and difficulty_level != "All":
        q = q.filter(Resource.difficulty_level == difficulty_level)
    if resource_type and resource_type != "All":
        q = q.filter(Resource.resource_type == resource_type)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Resource.title.ilike(like)) | (Resource.topic.ilike(like)) | (Resource.description.ilike(like)))

    items = q.order_by(Resource.category.asc(), Resource.resource_id.asc()).all()
    counts = _bookmark_counts(db)
    my_ids = _user_bookmarked_ids(db, current_user.user_id)
    return [_serialize_resource(r, counts, my_ids) for r in items]


@router.get("/trending")
def trending_resources(
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(Resource, func.count(ResourceBookmark.bookmark_id).label("bookmark_count"))
        .outerjoin(ResourceBookmark, Resource.resource_id == ResourceBookmark.resource_id)
        .group_by(Resource.resource_id)
        .order_by(func.count(ResourceBookmark.bookmark_id).desc(), Resource.resource_id.asc())
        .limit(limit)
        .all()
    )
    my_ids = _user_bookmarked_ids(db, current_user.user_id)
    total_resources = db.query(func.count(Resource.resource_id)).scalar() or 0
    total_bookmarks = db.query(func.count(ResourceBookmark.bookmark_id)).scalar() or 0
    leaderboard = [
        {
            "rank": idx + 1,
            "resource_id": r.resource_id,
            "title": r.title,
            "category": r.category,
            "topic": r.topic,
            "difficulty_level": r.difficulty_level,
            "resource_type": r.resource_type,
            "resource_url": r.resource_url,
            "estimated_duration": r.estimated_duration,
            "bookmark_count": int(cnt or 0),
            "is_bookmarked": r.resource_id in my_ids,
        }
        for idx, (r, cnt) in enumerate(rows)
    ]
    return {
        "total_resources": int(total_resources),
        "total_bookmarks": int(total_bookmarks),
        "leaderboard": leaderboard,
    }


@router.get("/bookmarks/me")
def my_bookmarks(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    items = (
        db.query(Resource)
        .join(ResourceBookmark, Resource.resource_id == ResourceBookmark.resource_id)
        .filter(ResourceBookmark.user_id == current_user.user_id)
        .order_by(ResourceBookmark.created_at.desc())
        .all()
    )
    counts = _bookmark_counts(db)
    my_ids = {r.resource_id for r in items}
    return [_serialize_resource(r, counts, my_ids) for r in items]


@router.post("/{resource_id}/bookmark")
def toggle_bookmark(
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = db.query(Resource).filter(Resource.resource_id == resource_id).first()
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")

    existing = (
        db.query(ResourceBookmark)
        .filter(ResourceBookmark.user_id == current_user.user_id, ResourceBookmark.resource_id == resource_id)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"resource_id": resource_id, "is_bookmarked": False}

    db.add(ResourceBookmark(user_id=current_user.user_id, resource_id=resource_id))
    db.commit()
    return {"resource_id": resource_id, "is_bookmarked": True}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_resource(
    payload: ResourceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    res = Resource(
        title=payload.title.strip(),
        category=payload.category,
        topic=payload.topic.strip(),
        description=payload.description.strip(),
        difficulty_level=payload.difficulty_level,
        resource_type=payload.resource_type,
        resource_url=payload.resource_url.strip(),
        estimated_duration=payload.estimated_duration,
        created_at=date.today(),
    )
    db.add(res)
    db.flush()
    db.add(
        StudentProgress(
            user_id=current_user.user_id,
            event_type="resource_added",
            section=res.category,
            summary=f"Resource added to {res.category} ({res.title}).",
        )
    )
    db.commit()
    db.refresh(res)
    return _serialize_resource(res, {}, set())


@router.put("/{resource_id}")
def update_resource(
    resource_id: int,
    payload: ResourceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    res = db.query(Resource).filter(Resource.resource_id == resource_id).first()
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(res, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    db.refresh(res)
    return _serialize_resource(res, _bookmark_counts(db), _user_bookmarked_ids(db, current_user.user_id))


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["teacher", "admin"])),
):
    res = db.query(Resource).filter(Resource.resource_id == resource_id).first()
    if not res:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    db.delete(res)
    db.commit()
    return None

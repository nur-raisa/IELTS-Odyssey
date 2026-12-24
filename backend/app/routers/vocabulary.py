from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models.entities import User, Vocabulary, VocabularyBookmark
from app.schemas.dto import VocabularyMasteryUpdate

router = APIRouter(prefix="/api/vocabulary", tags=["Vocabulary"])


@router.get("")
def list_vocabulary(
    topic: Optional[str] = Query(default=None),
    difficulty_level: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    only_bookmarked: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Vocabulary)
    if topic and topic != "All":
        q = q.filter(Vocabulary.topic == topic)
    if difficulty_level and difficulty_level != "All":
        q = q.filter(Vocabulary.difficulty_level == difficulty_level)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Vocabulary.word.ilike(like))
            | (Vocabulary.meaning.ilike(like))
            | (Vocabulary.synonym.ilike(like))
            | (Vocabulary.topic.ilike(like))
        )

    words = q.order_by(Vocabulary.word.asc()).all()
    saved_map = {
        b.vocabulary_id: b.mastery_status
        for b in db.query(VocabularyBookmark).filter(VocabularyBookmark.user_id == current_user.user_id).all()
    }
    topics = [r[0] for r in db.query(Vocabulary.topic).distinct().order_by(Vocabulary.topic.asc()).all()]

    items = []
    for w in words:
        is_saved = w.vocabulary_id in saved_map
        if only_bookmarked and not is_saved:
            continue
        items.append(
            {
                "vocabulary_id": w.vocabulary_id,
                "word": w.word,
                "meaning": w.meaning,
                "example_sentence": w.example_sentence,
                "synonym": w.synonym,
                "topic": w.topic,
                "difficulty_level": w.difficulty_level,
                "is_bookmarked": is_saved,
                "mastery_status": saved_map.get(w.vocabulary_id),
            }
        )
    return {"topics": topics, "items": items}


@router.post("/{vocabulary_id}/bookmark")
def toggle_vocab_bookmark(
    vocabulary_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    word = db.query(Vocabulary).filter(Vocabulary.vocabulary_id == vocabulary_id).first()
    if not word:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vocabulary entry not found.")

    existing = (
        db.query(VocabularyBookmark)
        .filter(VocabularyBookmark.user_id == current_user.user_id, VocabularyBookmark.vocabulary_id == vocabulary_id)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"vocabulary_id": vocabulary_id, "is_bookmarked": False, "mastery_status": None}

    bm = VocabularyBookmark(user_id=current_user.user_id, vocabulary_id=vocabulary_id, mastery_status="Learning")
    db.add(bm)
    db.commit()
    return {"vocabulary_id": vocabulary_id, "is_bookmarked": True, "mastery_status": "Learning"}


@router.patch("/{vocabulary_id}/mastery")
def update_mastery(
    vocabulary_id: int,
    payload: VocabularyMasteryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    bm = (
        db.query(VocabularyBookmark)
        .filter(VocabularyBookmark.user_id == current_user.user_id, VocabularyBookmark.vocabulary_id == vocabulary_id)
        .first()
    )
    if not bm:
        bm = VocabularyBookmark(
            user_id=current_user.user_id,
            vocabulary_id=vocabulary_id,
            mastery_status=payload.mastery_status,
        )
        db.add(bm)
    else:
        bm.mastery_status = payload.mastery_status
    db.commit()
    return {"vocabulary_id": vocabulary_id, "mastery_status": bm.mastery_status}

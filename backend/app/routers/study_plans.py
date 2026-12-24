from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.models.entities import Resource, StudyPlan, StudyPlanActivity, StudyPlanTask, User
from app.schemas.dto import StudyTaskCreate
from app.services.study_plan_service import generate_personalized_plan

router = APIRouter(prefix="/api/study-plans", tags=["Study Plans"])


def _serialize_plan_response(db: Session, user_id: int):
    plan = (
        db.query(StudyPlan)
        .filter(StudyPlan.user_id == user_id, StudyPlan.is_active == True)
        .order_by(StudyPlan.generated_at.desc())
        .first()
    )
    if plan:
        tasks = (
            db.query(StudyPlanTask, StudyPlanActivity, Resource)
            .outerjoin(StudyPlanActivity, StudyPlanTask.activity_id == StudyPlanActivity.activity_id)
            .outerjoin(Resource, StudyPlanActivity.learning_resource_id == Resource.resource_id)
            .filter(
                StudyPlanTask.user_id == user_id,
                (StudyPlanTask.plan_id == plan.plan_id) | (StudyPlanTask.plan_id.is_(None)),
            )
            .order_by(StudyPlanTask.is_completed.asc(), StudyPlanTask.due_date.asc(), StudyPlanTask.task_id.asc())
            .all()
        )
    else:
        tasks = (
            db.query(StudyPlanTask, StudyPlanActivity, Resource)
            .outerjoin(StudyPlanActivity, StudyPlanTask.activity_id == StudyPlanActivity.activity_id)
            .outerjoin(Resource, StudyPlanActivity.learning_resource_id == Resource.resource_id)
            .filter(StudyPlanTask.user_id == user_id)
            .order_by(StudyPlanTask.is_completed.asc(), StudyPlanTask.task_id.asc())
            .all()
        )

    return {
        "plan": (
            {
                "plan_id": plan.plan_id,
                "target_band": float(plan.target_band),
                "weakest_section": plan.weakest_section,
                "proficiency_level": plan.proficiency_level,
                "daily_study_hours": float(plan.daily_study_hours),
                "exam_date": plan.exam_date.isoformat() if plan.exam_date else None,
                "generated_at": plan.generated_at.isoformat(),
            }
            if plan
            else None
        ),
        "tasks": [
            {
                "task_id": t.task_id,
                "section": t.section,
                "title": t.title,
                "description": t.description,
                "estimated_duration": t.estimated_duration,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "is_completed": t.is_completed,
                "resource_id": r.resource_id if r else None,
                "resource_title": r.title if r else None,
            }
            for t, act, r in tasks
        ],
    }


@router.get("/me")
def get_my_study_plan(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _serialize_plan_response(db, current_user.user_id)


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_my_study_plan(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    generate_personalized_plan(db, current_user)
    return _serialize_plan_response(db, current_user.user_id)


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
def add_custom_task(
    payload: StudyTaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    active_plan = (
        db.query(StudyPlan)
        .filter(StudyPlan.user_id == current_user.user_id, StudyPlan.is_active == True)
        .first()
    )
    task = StudyPlanTask(
        plan_id=active_plan.plan_id if active_plan else None,
        user_id=current_user.user_id,
        section=payload.section,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        estimated_duration=payload.estimated_duration,
        due_date=payload.due_date,
        is_completed=False,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"task_id": task.task_id, "title": task.title, "section": task.section, "is_completed": task.is_completed}


@router.patch("/tasks/{task_id}/toggle")
def toggle_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = (
        db.query(StudyPlanTask)
        .filter(StudyPlanTask.task_id == task_id, StudyPlanTask.user_id == current_user.user_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study task not found.")
    task.is_completed = not task.is_completed
    task.completed_at = datetime.utcnow() if task.is_completed else None
    db.commit()
    return {"task_id": task.task_id, "is_completed": task.is_completed}


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = (
        db.query(StudyPlanTask)
        .filter(StudyPlanTask.task_id == task_id, StudyPlanTask.user_id == current_user.user_id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Study task not found.")
    db.delete(task)
    db.commit()
    return None

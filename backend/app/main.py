from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.routers import (
    analytics,
    auth,
    mocks,
    performance,
    profiles,
    questions,
    resources,
    study_plans,
    users,
    vocabulary,
)

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Database-driven IELTS preparation, analytics, and mock-test management API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(profiles.router)
app.include_router(resources.router)
app.include_router(questions.router)
app.include_router(mocks.router)
app.include_router(performance.router)
app.include_router(study_plans.router)
app.include_router(vocabulary.router)
app.include_router(analytics.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": settings.APP_NAME}


FRONTEND_FILE = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


@app.get("/", include_in_schema=False)
def serve_frontend():
    if FRONTEND_FILE.exists():
        return FileResponse(FRONTEND_FILE)
    return {"message": "IELTS Odyssey API is running. Visit /docs for interactive API documentation."}

"""FastAPI application entrypoint for Close the Loop."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from backend.routes import admin, ai, auth, citizen, grievance, notification, officer
from config.config import settings
from database.database import get_db, init_db
from database.models import Department, Grievance, User


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Backend API for the Close the Loop Civic Grievance Redressal & Data Integrity Portal.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve uploaded evidence and citizen Yes/No resolution photos
app.mount("/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR)), name="uploads")

# Register API routers under /api/v1
API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(grievance.router, prefix=API_PREFIX)
app.include_router(citizen.router, prefix=API_PREFIX)
app.include_router(officer.router, prefix=API_PREFIX)
app.include_router(admin.router, prefix=API_PREFIX)
app.include_router(notification.router, prefix=API_PREFIX)
app.include_router(ai.router, prefix=API_PREFIX)


@app.get("/")
def root() -> dict:
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}


@app.get(f"{API_PREFIX}/departments", tags=["Departments"])
def list_departments(db: Session = Depends(get_db)) -> list[dict]:
    items = db.query(Department).order_by(Department.name.asc()).all()
    return [
        {"id": d.id, "code": d.code, "name": d.name, "description": d.description}
        for d in items
    ]


@app.get(f"{API_PREFIX}/public/stats", tags=["Public"])
def public_stats(db: Session = Depends(get_db)) -> dict:
    """Live non-PII platform counts read directly from the application database."""
    citizens = db.query(User).filter(User.role == "citizen").count()
    submitted = db.query(Grievance).count()
    verified_resolved = (
        db.query(Grievance)
        .filter(Grievance.status.in_(["resolved", "closed"]))
        .count()
    )
    under_process = (
        db.query(Grievance)
        .filter(Grievance.status.notin_(["resolved", "closed", "rejected"]))
        .count()
    )
    return {
        "citizens": citizens,
        "submitted": submitted,
        "verified_resolved": verified_resolved,
        "under_process": under_process,
    }

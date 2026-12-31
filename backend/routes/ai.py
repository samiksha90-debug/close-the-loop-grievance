"""AI (Google Gemini), semantic search, and OpenStreetMap location routes."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.audit.audit_log import append_audit_block
from backend.routing.osm_service import geocode_address, reverse_geocode
from backend.security.privacy import get_current_user, require_role
from backend.services.embedding_service import find_similar_by_vector
from backend.services.gemini_service import (
    GeminiUnavailableError,
    analyze_grievance,
    citizen_chat,
    embed_text,
    is_gemini_configured,
    review_evidence_image,
)
from config.config import settings
from database.database import get_db
from database.models import Grievance, GrievanceEvidence, SLASetting, User

router = APIRouter(prefix="/ai", tags=["AI & Location Intelligence"])


class AnalyzeRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5)
    location_text: str = Field(default="", max_length=255)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    tracking_id: str | None = Field(default=None, max_length=32)


@router.get("/status")
def ai_status() -> dict:
    """Report AI & OSM integration availability without exposing any API key."""
    return {
        "gemini_configured": is_gemini_configured(),
        "gemini_model": settings.GEMINI_MODEL,
        "embedding_model": settings.GEMINI_EMBEDDING_MODEL,
        "duplicate_threshold": settings.DUPLICATE_SIMILARITY_THRESHOLD,
        "osm_endpoint": settings.OSM_NOMINATIM_URL,
    }


@router.post("/analyze")
def analyze_complaint(payload: AnalyzeRequest) -> dict:
    try:
        return analyze_grievance(
            title=payload.title,
            description=payload.description,
            location_text=payload.location_text,
        )
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini analysis failed: {exc}",
        ) from exc


@router.get("/similar")
def semantic_search_grievances(
    q: str = Query(..., min_length=3, max_length=400),
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
) -> dict:
    try:
        vec = embed_text(q)
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Embedding lookup failed: {exc}",
        ) from exc

    matches = find_similar_by_vector(db=db, query_vector=vec, min_score=0.3, limit=limit)
    return {"query": q, "count": len(matches), "matches": matches}


@router.post("/chat")
def ai_citizen_chat(payload: ChatRequest, db: Session = Depends(get_db)) -> dict:
    context_lines: list[str] = []
    slas = db.query(SLASetting).order_by(SLASetting.category.asc()).all()
    if slas:
        sla_summary = ", ".join(f"{s.category}: {s.resolution_hours}h" for s in slas)
        context_lines.append(f"Official SLA resolution timelines: {sla_summary}.")
    if payload.tracking_id:
        clean = payload.tracking_id.strip().lstrip("#")
        g = db.query(Grievance).filter(Grievance.tracking_id == clean).first()
        if g:
            context_lines.append(
                f"Tracking ID #{g.tracking_id}: category={g.category}, status={g.status}, "
                f"ward={g.ward or 'unspecified'}, priority={g.priority}."
            )
    try:
        return citizen_chat(message=payload.message, context_summary="\n".join(context_lines))
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini chat failed: {exc}",
        ) from exc


@router.post("/evidence/{evidence_id}/review")
def ai_review_evidence(
    evidence_id: int,
    current_user: User = Depends(require_role("officer", "admin")),
    db: Session = Depends(get_db),
) -> dict:
    ev = db.query(GrievanceEvidence).filter(GrievanceEvidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence record not found")

    g = db.query(Grievance).filter(Grievance.id == ev.grievance_id).first()
    disk_path = settings.UPLOAD_DIR / f"grievance_{ev.grievance_id}" / ev.file_name
    if not disk_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence file missing on disk")

    ext = Path(ev.file_name).suffix.lower()
    mime = "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg"
    try:
        review = review_evidence_image(
            image_bytes=disk_path.read_bytes(),
            mime_type=mime,
            grievance_title=g.title if g else f"Grievance #{ev.grievance_id}",
            evidence_type=ev.evidence_type,
        )
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini vision review failed: {exc}",
        ) from exc

    ev.ai_verified = review["verified"]
    ev.ai_confidence = review["confidence"]
    ev.ai_notes = f"[Gemini {review['model']}] {review['notes']}"
    append_audit_block(
        db=db,
        action="ai_evidence_reviewed",
        grievance_id=ev.grievance_id,
        actor_user_id=current_user.id,
        payload={
            "evidence_id": ev.id,
            "verified": ev.ai_verified,
            "confidence": ev.ai_confidence,
            "model": review["model"],
        },
    )
    db.commit()
    db.refresh(ev)
    return {
        "evidence_id": ev.id,
        "ai_verified": ev.ai_verified,
        "ai_confidence": ev.ai_confidence,
        "ai_notes": ev.ai_notes,
        "model": review["model"],
    }


@router.get("/location/geocode")
def osm_geocode(q: str = Query(..., min_length=3, max_length=255)) -> dict:
    result = geocode_address(q)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Location not found via OpenStreetMap Nominatim (or service unreachable).",
        )
    return result


@router.get("/location/reverse")
def osm_reverse_geocode(lat: float = Query(...), lon: float = Query(...)) -> dict:
    result = reverse_geocode(lat, lon)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Address not found via OpenStreetMap Nominatim (or service unreachable).",
        )
    return result

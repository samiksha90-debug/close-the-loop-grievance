"""Grievance registration service: creates record, routes officer, logs audit block."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.audit.audit_log import append_audit_block
from backend.routing.location_resolver import normalize_ward
from backend.routing.osm_service import geocode_address, reverse_geocode
from backend.routing.routing_engine import (
    assign_officer,
    resolve_department,
    resolve_sla_due_at,
)
from backend.services.embedding_service import embed_and_check_duplicates
from backend.services.gemini_service import analyze_grievance, is_gemini_configured
from database.models import Grievance, GrievanceStatusHistory, Notification, User


def generate_tracking_id(db: Session) -> str:
    """Generate a unique human-readable tracking ID like #CLT-2026-1001."""
    year = datetime.now(timezone.utc).year
    last = db.query(Grievance).order_by(Grievance.id.desc()).first()
    seq = 1001 + (last.id if last else 0)
    candidate = f"CLT-{year}-{seq}"
    while db.query(Grievance).filter(Grievance.tracking_id == candidate).first():
        seq += 1
        candidate = f"CLT-{year}-{seq}"
    return candidate


def register_grievance(
    db: Session,
    citizen: User,
    title: str,
    description: str,
    category: str,
    location_text: str = "",
    ward: str = "",
    latitude: float | None = None,
    longitude: float | None = None,
    priority: str = "medium",
) -> Grievance:
    """Create a grievance, auto-route to department/officer, and record history & audit."""
    norm_category = (category or "other").strip().lower()
    norm_priority = (priority or "medium").strip().lower()
    norm_ward = normalize_ward(ward, location_text)

    # Enrich missing coordinates/ward using OpenStreetMap Nominatim (graceful fallback)
    if (latitude is None or longitude is None) and location_text.strip():
        geo = geocode_address(location_text)
        if geo:
            latitude = geo["latitude"]
            longitude = geo["longitude"]
            if not norm_ward and geo.get("ward_hint"):
                norm_ward = geo["ward_hint"]
    elif latitude is not None and longitude is not None and not location_text.strip():
        rev = reverse_geocode(latitude, longitude)
        if rev:
            location_text = rev["display_name"][:250]
            if not norm_ward and rev.get("ward_hint"):
                norm_ward = rev["ward_hint"]

    # Optional real Gemini AI triage (skipped cleanly when GEMINI_API_KEY is unset)
    ai_meta: dict = {}
    if is_gemini_configured():
        try:
            ai_meta = analyze_grievance(title=title, description=description, location_text=location_text)
            if norm_category == "other" and ai_meta.get("suggested_category"):
                norm_category = ai_meta["suggested_category"]
            if norm_priority == "medium" and ai_meta.get("suggested_priority"):
                norm_priority = ai_meta["suggested_priority"]
        except Exception:
            ai_meta = {}

    department = resolve_department(db, norm_category)
    officer = assign_officer(db, department.id if department else None, norm_ward)
    sla_due_at = resolve_sla_due_at(db, norm_category)
    tracking_id = generate_tracking_id(db)

    initial_status = "assigned" if officer else "submitted"
    grievance = Grievance(
        tracking_id=tracking_id,
        title=title.strip(),
        description=description.strip(),
        category=norm_category,
        location_text=location_text.strip(),
        ward=norm_ward,
        latitude=latitude,
        longitude=longitude,
        status=initial_status,
        priority=norm_priority,
        citizen_id=citizen.id,
        department_id=department.id if department else None,
        assigned_officer_id=officer.id if officer else None,
        sla_due_at=sla_due_at,
        ai_summary=ai_meta.get("summary", ""),
        ai_suggested_category=ai_meta.get("suggested_category"),
        ai_suggested_priority=ai_meta.get("suggested_priority"),
        ai_confidence=ai_meta.get("confidence"),
    )
    db.add(grievance)
    db.flush()

    # Optional semantic duplicate detection & embedding persistence
    if is_gemini_configured():
        try:
            emb_res = embed_and_check_duplicates(db, grievance)
            dupes = emb_res.get("duplicates") or []
            if dupes:
                grievance.duplicate_of_tracking_id = dupes[0]["tracking_id"]
        except Exception:
            pass

    db.add(
        GrievanceStatusHistory(
            grievance_id=grievance.id,
            from_status=None,
            to_status="submitted",
            note="Grievance submitted by citizen",
            changed_by_user_id=citizen.id,
        )
    )
    if officer:
        db.add(
            GrievanceStatusHistory(
                grievance_id=grievance.id,
                from_status="submitted",
                to_status="assigned",
                note=f"Auto-assigned to {officer.full_name} ({department.name if department else 'General'})",
                changed_by_user_id=None,
            )
        )
        db.add(
            Notification(
                user_id=officer.id,
                grievance_id=grievance.id,
                title=f"New Grievance Assigned: {tracking_id}",
                message=f"{grievance.title} ({norm_category}) has been assigned to you.",
            )
        )

    append_audit_block(
        db=db,
        action="grievance_registered",
        grievance_id=grievance.id,
        actor_user_id=citizen.id,
        payload={
            "tracking_id": tracking_id,
            "category": norm_category,
            "department_code": department.code if department else None,
            "assigned_officer_id": officer.id if officer else None,
            "ward": norm_ward,
            "priority": grievance.priority,
        },
    )

    db.commit()
    db.refresh(grievance)
    return grievance

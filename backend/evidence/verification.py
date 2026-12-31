"""Evidence file storage, SHA-256 hashing, and basic verification checks."""

from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from config.config import settings
from database.models import GrievanceEvidence

ALLOWED_EVIDENCE_TYPES = {"before", "after", "citizen_yes", "citizen_no", "supporting"}


def _safe_filename(original_name: str) -> str:
    name = Path(original_name or "upload.jpg").name
    stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(name).stem)[:60] or "evidence"
    ext = Path(name).suffix.lower()
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(settings.ALLOWED_IMAGE_EXTENSIONS)}",
        )
    return f"{stem}_{uuid.uuid4().hex[:10]}{ext}"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def save_evidence_file(
    db: Session,
    grievance_id: int,
    uploaded_by_user_id: int,
    evidence_type: str,
    upload: UploadFile,
) -> GrievanceEvidence:
    """Validate, persist, hash, and record an uploaded evidence photo."""
    ev_type = evidence_type.strip().lower()
    if ev_type not in ALLOWED_EVIDENCE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid evidence_type. Allowed: {', '.join(sorted(ALLOWED_EVIDENCE_TYPES))}",
        )

    content = await upload.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit",
        )

    safe_name = _safe_filename(upload.filename or "photo.jpg")
    grievance_dir = settings.UPLOAD_DIR / f"grievance_{grievance_id}"
    grievance_dir.mkdir(parents=True, exist_ok=True)
    dest = grievance_dir / safe_name
    dest.write_bytes(content)

    sha256_hash = compute_sha256(content)
    verification = verify_evidence_metadata(content, ev_type, db, grievance_id, sha256_hash)

    evidence = GrievanceEvidence(
        grievance_id=grievance_id,
        uploaded_by_user_id=uploaded_by_user_id,
        evidence_type=ev_type,
        file_name=safe_name,
        file_path=f"/uploads/grievance_{grievance_id}/{safe_name}",
        sha256_hash=sha256_hash,
        ai_verified=verification["verified"],
        ai_confidence=verification["confidence"],
        ai_notes=verification["notes"],
    )
    db.add(evidence)
    db.flush()
    return evidence


def verify_evidence_metadata(
    data: bytes,
    evidence_type: str,
    db: Session,
    grievance_id: int,
    sha256_hash: str,
) -> dict[str, Any]:
    """Perform deterministic integrity checks (duplicate detection, size sanity)."""
    duplicate = (
        db.query(GrievanceEvidence)
        .filter(
            GrievanceEvidence.sha256_hash == sha256_hash,
            GrievanceEvidence.grievance_id != grievance_id,
        )
        .first()
    )
    if duplicate:
        return {
            "verified": False,
            "confidence": 0.2,
            "notes": f"Duplicate image hash detected (matches grievance #{duplicate.grievance_id}).",
        }

    # Basic image magic-byte check
    is_jpeg = data[:3] == b"\xff\xd8\xff"
    is_png = data[:8] == b"\x89PNG\r\n\x1a\n"
    is_webp = data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if not (is_jpeg or is_png or is_webp):
        return {
            "verified": False,
            "confidence": 0.3,
            "notes": "File header does not match standard JPEG/PNG/WebP signature.",
        }

    if len(data) < 1024:
        return {
            "verified": True,
            "confidence": 0.65,
            "notes": f"Valid {evidence_type} image header, small file size.",
        }

    return {
        "verified": True,
        "confidence": 0.92,
        "notes": f"Unique {evidence_type} image verified with valid signature and SHA-256 hash.",
    }

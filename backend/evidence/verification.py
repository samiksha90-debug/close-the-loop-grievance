"""Evidence upload, download authorization, and checksum verification."""

from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.audit.audit_log import record_audit_event
from backend.evidence.storage import EvidenceStorage, LocalFilesystemStorage
from backend.exceptions import AuthorizationError, NotFoundError, ValidationError
from config.config import Settings, get_settings
from database.database import ActorContext
from database.models import Grievance, GrievanceEvidence


def get_storage(settings: Settings | None = None) -> EvidenceStorage:
    """Return configured EvidenceStorage backend."""
    cfg = settings or get_settings()
    return LocalFilesystemStorage(cfg.evidence_storage_path)


def _authorize_grievance_access(actor: ActorContext, grievance: Grievance) -> None:
    if actor.actor_type == "CITIZEN":
        if grievance.citizen_id != actor.actor_id:
            raise AuthorizationError("Citizens may only access evidence on their own grievances.")
        return
    if actor.actor_type == "STAFF":
        if actor.role == "ADMIN" and actor.admin_type == "SUPERIOR_ADMIN":
            return
        if grievance.department_id != actor.department_id:
            raise AuthorizationError("Staff may only access evidence within their department.")
        return
    raise AuthorizationError("Unauthorized actor.")


def upload_evidence(
    session: Session,
    *,
    actor: ActorContext,
    grievance_id: UUID,
    original_filename: str,
    mime_type: str,
    content: bytes,
    evidence_type: str = "GENERAL",
    storage: EvidenceStorage | None = None,
    settings: Settings | None = None,
) -> GrievanceEvidence:
    """Validate, store, and record evidence metadata for a grievance."""
    cfg = settings or get_settings()
    grievance = session.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    _authorize_grievance_access(actor, grievance)

    if len(content) == 0:
        raise ValidationError("Uploaded file cannot be empty.")
    if len(content) > cfg.max_upload_size_bytes:
        raise ValidationError(
            f"File exceeds maximum allowed size of {cfg.max_upload_size_mb} MB."
        )
    normalized_mime = mime_type.strip().lower()
    if normalized_mime not in cfg.allowed_mime_types:
        raise ValidationError(f"Unsupported file MIME type: {mime_type}")

    store = storage or get_storage(cfg)
    ext = Path(original_filename).suffix
    storage_key, checksum = store.save(content, extension=ext)

    record = GrievanceEvidence(
        grievance_id=grievance_id,
        uploaded_by_citizen=actor.actor_id if actor.actor_type == "CITIZEN" else None,
        uploaded_by_staff=actor.actor_id if actor.actor_type == "STAFF" else None,
        original_filename=Path(original_filename).name[:255] or "upload",
        storage_key=storage_key,
        mime_type=normalized_mime,
        file_size_bytes=len(content),
        evidence_type=evidence_type,
        scan_status="PENDING",
        sha256_checksum=checksum,
    )
    session.add(record)
    session.flush()

    record_audit_event(
        session,
        actor=actor,
        action="EVIDENCE_UPLOADED",
        entity_type="grievance_evidence",
        entity_id=record.evidence_id,
        new_values={
            "grievance_id": str(grievance_id),
            "mime_type": normalized_mime,
            "file_size_bytes": len(content),
            "sha256_checksum": checksum,
        },
    )
    return record


def download_evidence(
    session: Session,
    *,
    actor: ActorContext,
    evidence_id: UUID,
    storage: EvidenceStorage | None = None,
) -> tuple[GrievanceEvidence, bytes]:
    """Authorize and read evidence bytes, verifying SHA-256 integrity if present."""
    record = session.get(GrievanceEvidence, evidence_id)
    if record is None or record.deleted_at is not None:
        raise NotFoundError("Evidence record not found.")
    grievance = session.get(Grievance, record.grievance_id)
    if grievance is None:
        raise NotFoundError("Parent grievance not found.")
    _authorize_grievance_access(actor, grievance)

    store = storage or get_storage()
    data = store.read(record.storage_key)

    if record.sha256_checksum:
        import hashlib

        actual = hashlib.sha256(data).hexdigest()
        if actual != record.sha256_checksum:
            raise ValidationError("Evidence integrity check failed (SHA-256 mismatch).")
    return record, data


def list_grievance_evidence(
    session: Session, *, actor: ActorContext, grievance_id: UUID
) -> list[GrievanceEvidence]:
    """List non-deleted evidence metadata for an authorized grievance."""
    grievance = session.get(Grievance, grievance_id)
    if grievance is None:
        raise NotFoundError("Grievance not found.")
    _authorize_grievance_access(actor, grievance)
    stmt = (
        select(GrievanceEvidence)
        .where(
            GrievanceEvidence.grievance_id == grievance_id,
            GrievanceEvidence.deleted_at.is_(None),
        )
        .order_by(GrievanceEvidence.uploaded_at.desc())
    )
    return list(session.scalars(stmt).all())

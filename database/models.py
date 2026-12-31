"""SQLAlchemy ORM models for Close the Loop."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from database.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)

    users = relationship("User", back_populates="department")
    grievances = relationship("Grievance", back_populates="department")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=False, index=True)
    mobile = Column(String(24), default="")
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, index=True)  # citizen | officer | admin
    employee_id = Column(String(40), nullable=True)
    ward = Column(String(64), default="")
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    is_verified = Column(Boolean, default=False, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    department = relationship("Department", back_populates="users")
    submitted_grievances = relationship(
        "Grievance",
        foreign_keys="Grievance.citizen_id",
        back_populates="citizen",
    )
    assigned_grievances = relationship(
        "Grievance",
        foreign_keys="Grievance.assigned_officer_id",
        back_populates="assigned_officer",
    )
    notifications = relationship("Notification", back_populates="user")


class OTPCode(Base):
    __tablename__ = "otp_codes"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(160), nullable=False, index=True)
    code = Column(String(6), nullable=False)
    purpose = Column(String(20), nullable=False)  # login | register | reset
    is_used = Column(Boolean, default=False, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class Grievance(Base):
    __tablename__ = "grievances"

    id = Column(Integer, primary_key=True, index=True)
    tracking_id = Column(String(32), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(40), nullable=False, index=True)
    location_text = Column(String(255), default="")
    ward = Column(String(64), default="")
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    status = Column(String(32), default="submitted", nullable=False, index=True)
    priority = Column(String(16), default="medium", nullable=False)
    citizen_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    assigned_officer_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    sla_due_at = Column(DateTime, nullable=True)
    citizen_confirmed = Column(Boolean, nullable=True)
    citizen_feedback = Column(Text, default="")
    ai_summary = Column(Text, default="")
    ai_suggested_category = Column(String(40), nullable=True)
    ai_suggested_priority = Column(String(16), nullable=True)
    ai_confidence = Column(Float, nullable=True)
    duplicate_of_tracking_id = Column(String(32), nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
    resolved_at = Column(DateTime, nullable=True)

    citizen = relationship(
        "User",
        foreign_keys=[citizen_id],
        back_populates="submitted_grievances",
    )
    assigned_officer = relationship(
        "User",
        foreign_keys=[assigned_officer_id],
        back_populates="assigned_grievances",
    )
    department = relationship("Department", back_populates="grievances")
    history = relationship(
        "GrievanceStatusHistory",
        back_populates="grievance",
        order_by="GrievanceStatusHistory.created_at",
    )
    evidence = relationship("GrievanceEvidence", back_populates="grievance")


class GrievanceStatusHistory(Base):
    __tablename__ = "grievance_status_history"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(Integer, ForeignKey("grievances.id"), nullable=False, index=True)
    from_status = Column(String(32), nullable=True)
    to_status = Column(String(32), nullable=False)
    note = Column(Text, default="")
    changed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    grievance = relationship("Grievance", back_populates="history")


class GrievanceEvidence(Base):
    __tablename__ = "grievance_evidence"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(Integer, ForeignKey("grievances.id"), nullable=False, index=True)
    uploaded_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    evidence_type = Column(String(32), nullable=False)  # before | after | citizen_yes | citizen_no | supporting
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    ai_verified = Column(Boolean, nullable=True)
    ai_confidence = Column(Float, nullable=True)
    ai_notes = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)

    grievance = relationship("Grievance", back_populates="evidence")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    block_index = Column(Integer, unique=True, nullable=False, index=True)
    grievance_id = Column(Integer, ForeignKey("grievances.id"), nullable=True, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(80), nullable=False)
    payload_json = Column(Text, nullable=False)
    prev_hash = Column(String(64), nullable=False)
    curr_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=utcnow)


class SLASetting(Base):
    __tablename__ = "sla_settings"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(40), unique=True, nullable=False, index=True)
    resolution_hours = Column(Integer, default=48, nullable=False)
    escalation_hours = Column(Integer, default=60, nullable=False)
    auto_escalate = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class GrievanceEmbedding(Base):
    __tablename__ = "grievance_embeddings"

    id = Column(Integer, primary_key=True, index=True)
    grievance_id = Column(Integer, ForeignKey("grievances.id"), unique=True, nullable=False, index=True)
    model_name = Column(String(80), nullable=False, default="gemini-embedding-001")
    source_text = Column(Text, default="")
    embedding_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    grievance_id = Column(Integer, ForeignKey("grievances.id"), nullable=True)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    user = relationship("User", back_populates="notifications")

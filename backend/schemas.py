"""Pydantic v2 request and response schemas for Incursion API v1."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OrmOut(BaseModel):
    """Base output schema converting ORM objects without exposing raw DB internals."""

    model_config = ConfigDict(from_attributes=True)


# --- Auth ---
class CitizenRegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class OfficerRegisterRequest(BaseModel):
    employee_id: str = Field(min_length=2, max_length=50)
    full_name: str = Field(min_length=2, max_length=150)
    official_email: str = Field(min_length=5, max_length=255)
    mobile_number: str = Field(min_length=8, max_length=15)
    password: str = Field(min_length=8, max_length=128)
    department_id: UUID
    institution_id: UUID
    designation_id: UUID


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    actor_type: str
    role: str
    actor_id: UUID


# --- Citizen & Staff Profiles ---
class CitizenProfileOut(OrmOut):
    citizen_id: UUID
    full_name: str
    email: str
    account_status: str
    created_at: datetime


class StaffAccountOut(OrmOut):
    staff_id: UUID
    employee_id: str
    full_name: str
    official_email: str
    role: str
    account_status: str


# --- Reference ---
class DistrictOut(OrmOut):
    district_id: UUID
    district_name: str
    district_code: str
    state_name: str
    status: str


class DepartmentOut(OrmOut):
    department_id: UUID
    district_id: UUID
    department_name: str
    department_code: str
    status: str


class CategoryOut(OrmOut):
    category_id: UUID
    department_id: UUID
    category_name: str
    default_sla_hours: int | None
    status: str


# --- Grievances ---
class GrievanceCreateRequest(BaseModel):
    district_id: UUID
    department_id: UUID
    category_id: UUID
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=5000)
    location_details: str | None = Field(default=None, max_length=1000)
    priority: Literal["LOW", "NORMAL", "HIGH", "URGENT"] = "NORMAL"


class GrievanceOut(OrmOut):
    grievance_id: UUID
    tracking_number: int
    citizen_id: UUID
    department_id: UUID
    category_id: UUID
    district_id: UUID
    subject: str
    description: str
    location_details: str | None
    status: str
    priority: str
    submitted_at: datetime
    updated_at: datetime
    closed_at: datetime | None


class GrievanceStatusUpdateRequest(BaseModel):
    new_status: Literal["UNDER_REVIEW", "IN_PROGRESS", "REJECTED"]
    reason: str | None = Field(default=None, max_length=1000)


class GrievanceAssignRequest(BaseModel):
    officer_id: UUID
    reason: str | None = Field(default=None, max_length=1000)


class ResolutionCreateRequest(BaseModel):
    resolution_details: str = Field(min_length=5, max_length=5000)


class ResolutionRespondRequest(BaseModel):
    response: Literal["ACCEPTED", "DISPUTED"]
    response_details: str | None = Field(default=None, max_length=2000)


class ResolutionOut(OrmOut):
    resolution_id: UUID
    grievance_id: UUID
    submitted_by: UUID
    resolution_details: str
    submitted_at: datetime
    citizen_response: str
    citizen_response_details: str | None
    citizen_responded_at: datetime | None


class EvidenceOut(OrmOut):
    evidence_id: UUID
    grievance_id: UUID
    original_filename: str
    mime_type: str
    file_size_bytes: int
    evidence_type: str
    scan_status: str
    sha256_checksum: str | None
    uploaded_at: datetime


class NotificationOut(OrmOut):
    notification_id: UUID
    grievance_id: UUID | None
    event_type: str
    title: str
    message: str
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class CreateDepartmentAdminRequest(BaseModel):
    employee_id: str = Field(min_length=2, max_length=50)
    full_name: str = Field(min_length=2, max_length=150)
    official_email: str = Field(min_length=5, max_length=255)
    mobile_number: str = Field(min_length=8, max_length=15)
    password: str = Field(min_length=8, max_length=128)
    department_id: UUID


class CitizenProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)


class StatusHistoryOut(OrmOut):
    history_id: UUID
    grievance_id: UUID
    previous_status: str | None
    new_status: str
    change_reason: str | None
    changed_at: datetime


class DepartmentCreateRequest(BaseModel):
    district_id: UUID
    department_name: str = Field(min_length=2, max_length=150)
    department_code: str = Field(min_length=2, max_length=50)
    description: str | None = None


class SlaPolicyCreateRequest(BaseModel):
    department_id: UUID | None = None
    category_id: UUID | None = None
    priority: Literal["LOW", "NORMAL", "HIGH", "URGENT"] | None = None
    response_hours: int = Field(ge=1, le=720)
    resolution_hours: int = Field(ge=1, le=2160)
    escalation_warning_hours: int = Field(ge=1, le=2160)
    use_working_days: bool = False


class SlaPolicyOut(OrmOut):
    policy_id: UUID
    department_id: UUID | None
    category_id: UUID | None
    priority: str | None
    response_hours: int
    resolution_hours: int
    escalation_warning_hours: int
    use_working_days: bool
    is_active: bool


"""Authentication routes: register, login, OTP send/verify, and current user."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.security.privacy import (
    create_access_token,
    generate_otp_code,
    get_current_user,
    hash_password,
    verify_password,
)
from config.config import settings
from database.database import get_db
from database.models import Department, OTPCode, User

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    mobile: str = Field(default="", max_length=24)
    role: str = Field(default="citizen")  # citizen | officer | admin
    employee_id: str | None = Field(default=None, max_length=40)
    ward: str = Field(default="", max_length=64)
    department_code: str | None = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    email: str
    password: str


class OTPSendRequest(BaseModel):
    email: str
    purpose: str = Field(default="login")  # login | register | reset


class OTPVerifyRequest(BaseModel):
    email: str
    code: str = Field(..., min_length=6, max_length=6)
    purpose: str = Field(default="login")


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "mobile": user.mobile,
        "role": user.role,
        "employee_id": user.employee_id,
        "ward": user.ward,
        "department_id": user.department_id,
        "department_code": user.department.code if user.department else None,
        "department_name": user.department.name if user.department else None,
        "is_verified": user.is_verified,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> dict:
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid email address",
        )

    role = payload.role.strip().lower()
    if role not in {"citizen", "officer", "admin"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role must be citizen, officer, or admin",
        )

    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    department_id = None
    if payload.department_code:
        dept = (
            db.query(Department)
            .filter(Department.code == payload.department_code.strip().lower())
            .first()
        )
        if not dept:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown department code: {payload.department_code}",
            )
        department_id = dept.id

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        mobile=payload.mobile.strip(),
        password_hash=hash_password(payload.password),
        role=role,
        employee_id=payload.employee_id.strip() if payload.employee_id else None,
        ward=payload.ward.strip(),
        department_id=department_id,
        is_verified=False,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user_id=user.id, role=user.role, email=user.email)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> dict:
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    token = create_access_token(user_id=user.id, role=user.role, email=user.email)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


@router.post("/otp/send")
def send_otp(payload: OTPSendRequest, db: Session = Depends(get_db)) -> dict:
    email = payload.email.strip().lower()
    purpose = payload.purpose.strip().lower()
    if purpose not in {"login", "register", "reset"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Purpose must be login, register, or reset",
        )

    code = generate_otp_code()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)

    otp = OTPCode(
        email=email,
        code=code,
        purpose=purpose,
        is_used=False,
        expires_at=expires_at,
    )
    db.add(otp)
    db.commit()

    response = {
        "message": f"OTP sent to {email}",
        "expires_in_minutes": settings.OTP_EXPIRE_MINUTES,
    }
    if settings.DEBUG:
        response["debug_otp"] = code
    return response


@router.post("/otp/verify")
def verify_otp(payload: OTPVerifyRequest, db: Session = Depends(get_db)) -> dict:
    email = payload.email.strip().lower()
    purpose = payload.purpose.strip().lower()
    now = datetime.now(timezone.utc)

    otp = (
        db.query(OTPCode)
        .filter(
            OTPCode.email == email,
            OTPCode.code == payload.code.strip(),
            OTPCode.purpose == purpose,
            OTPCode.is_used.is_(False),
        )
        .order_by(OTPCode.created_at.desc())
        .first()
    )
    if not otp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OTP code",
        )

    expires_at = otp.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP code has expired",
        )

    otp.is_used = True
    user = db.query(User).filter(User.email == email).first()
    if user:
        user.is_verified = True
    db.commit()

    result: dict = {"verified": True, "email": email, "purpose": purpose}
    if user and purpose == "login":
        result["access_token"] = create_access_token(
            user_id=user.id, role=user.role, email=user.email
        )
        result["token_type"] = "bearer"
        result["user"] = _serialize_user(user)
    return result


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)) -> dict:
    return _serialize_user(current_user)

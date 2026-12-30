"""Password hashing, JWT tokens, and FastAPI authentication/authorization dependencies."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.exceptions import AuthenticationError, AuthorizationError
from config.config import Settings, get_settings
from database.database import ActorContext, get_db
from database.models import AdminProfile, CitizenAccount, OfficerProfile, StaffAccount

_PASSWORD_HASHER = PasswordHasher()
_BEARER_SCHEME = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if len(plain_password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    return _PASSWORD_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False


def create_access_token(
    *,
    subject_id: UUID,
    actor_type: str,
    role: str,
    settings: Settings | None = None,
) -> str:
    """Create a signed JWT access token."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(subject_id),
        "actor_type": actor_type,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=cfg.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(
        payload,
        cfg.jwt_secret_key.get_secret_value(),
        algorithm=cfg.jwt_algorithm,
    )


def decode_access_token(token: str, settings: Settings | None = None) -> dict[str, str]:
    """Decode and validate a JWT access token."""
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            cfg.jwt_secret_key.get_secret_value(),
            algorithms=[cfg.jwt_algorithm],
        )
        return payload
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid or expired authentication token.") from exc


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Server-verified authenticated user context."""

    actor: ActorContext
    email: str
    full_name: str
    verification_status: str | None = None


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_BEARER_SCHEME)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthenticatedUser:
    """Authenticate Bearer JWT and verify live account status in PostgreSQL."""
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Authentication credentials were not provided.")

    payload = decode_access_token(credentials.credentials, settings)
    try:
        subject_id = UUID(str(payload["sub"]))
    except (KeyError, ValueError) as exc:
        raise AuthenticationError("Malformed token subject.") from exc

    actor_type = payload.get("actor_type")
    if actor_type == "CITIZEN":
        citizen = db.get(CitizenAccount, subject_id)
        if citizen is None or citizen.account_status != "ACTIVE":
            raise AuthenticationError("Citizen account is inactive or does not exist.")
        return AuthenticatedUser(
            actor=ActorContext(actor_type="CITIZEN", actor_id=citizen.citizen_id, role="CITIZEN"),
            email=citizen.email,
            full_name=citizen.full_name,
        )

    if actor_type == "STAFF":
        staff = db.get(StaffAccount, subject_id)
        if staff is None or staff.account_status != "ACTIVE":
            raise AuthenticationError("Staff account is inactive or does not exist.")
        if staff.role == "ADMIN":
            admin = db.get(AdminProfile, staff.staff_id)
            if admin is None or not admin.is_active:
                raise AuthorizationError("Administrator profile is inactive.")
            return AuthenticatedUser(
                actor=ActorContext(
                    actor_type="STAFF",
                    actor_id=staff.staff_id,
                    role="ADMIN",
                    admin_type=admin.admin_type,
                    department_id=admin.department_id,
                ),
                email=staff.official_email,
                full_name=staff.full_name,
            )
        if staff.role == "OFFICER":
            officer = db.get(OfficerProfile, staff.staff_id)
            if officer is None:
                raise AuthorizationError("Officer profile does not exist.")
            return AuthenticatedUser(
                actor=ActorContext(
                    actor_type="STAFF",
                    actor_id=staff.staff_id,
                    role="OFFICER",
                    department_id=officer.department_id,
                ),
                email=staff.official_email,
                full_name=staff.full_name,
                verification_status=officer.verification_status,
            )

    raise AuthenticationError("Unsupported actor type.")


def require_citizen(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """Require an authenticated active citizen."""
    if user.actor.actor_type != "CITIZEN":
        raise AuthorizationError("Citizen access required.")
    return user


def require_verified_officer(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """Require an authenticated, active, verified officer."""
    if user.actor.role != "OFFICER":
        raise AuthorizationError("Officer access required.")
    if user.verification_status != "VERIFIED":
        raise AuthorizationError("Officer profile must be VERIFIED.")
    return user


def require_admin(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """Require an authenticated active Superior or Department Admin."""
    if user.actor.role != "ADMIN":
        raise AuthorizationError("Administrator access required.")
    return user


def require_superior_admin(
    user: Annotated[AuthenticatedUser, Depends(require_admin)],
) -> AuthenticatedUser:
    """Require an authenticated active Superior Admin."""
    if user.actor.admin_type != "SUPERIOR_ADMIN":
        raise AuthorizationError("Superior Administrator authority required.")
    return user


def extract_client_meta(
    user_agent: Annotated[str | None, Header()] = None,
) -> dict[str, str | None]:
    """Extract safe request metadata for audit logs."""
    return {"user_agent": user_agent}

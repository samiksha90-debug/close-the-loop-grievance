"""Domain exceptions and PostgreSQL error mapping."""

from sqlalchemy.exc import DBAPIError, IntegrityError


class IncursionError(Exception):
    """Base application error."""

    status_code: int = 400

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = status_code
        self.message = message


class AuthenticationError(IncursionError):
    status_code = 401


class AuthorizationError(IncursionError):
    status_code = 403


class NotFoundError(IncursionError):
    status_code = 404


class ConflictError(IncursionError):
    status_code = 409


class InvalidStateTransitionError(IncursionError):
    status_code = 422


class ValidationError(IncursionError):
    status_code = 422


def map_db_error(exc: DBAPIError) -> IncursionError:
    """Translate PostgreSQL integrity/trigger errors to safe domain exceptions."""
    sqlstate = getattr(getattr(exc, "orig", None), "sqlstate", None)
    raw_msg = str(getattr(exc, "orig", exc)).splitlines()[0]

    if sqlstate == "23505":
        return ConflictError("A conflicting unique record already exists.")
    if sqlstate == "23503":
        return ValidationError("Referenced parent record does not exist or is restricted.")
    if sqlstate == "23514":
        return ValidationError("Submitted data violates a database constraint.")
    if sqlstate == "P0001":
        # Trigger RAISE EXCEPTION messages are domain-authored
        clean = raw_msg.split("CONTEXT:")[0].strip()
        return InvalidStateTransitionError(clean)
    if isinstance(exc, IntegrityError):
        return ConflictError("Database integrity constraint violated.")
    return IncursionError("Database operation failed.", status_code=500)

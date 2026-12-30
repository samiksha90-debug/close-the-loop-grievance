"""FastAPI application entrypoint for Incursion."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DBAPIError

from backend.exceptions import IncursionError, map_db_error
from backend.routes import admin, auth, citizen, grievance, notification, officer
from config.config import get_settings
from database.database import check_database_health

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(IncursionError)
async def handle_incursion_error(_request: Request, exc: IncursionError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(DBAPIError)
async def handle_db_error(_request: Request, exc: DBAPIError) -> JSONResponse:
    mapped = map_db_error(exc)
    return JSONResponse(status_code=mapped.status_code, content={"detail": mapped.message})


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    db_health = check_database_health(settings)
    return {
        "app": settings.app_name,
        "environment": settings.app_env,
        "database_status": db_health["status"],
    }


API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(citizen.router, prefix=API_PREFIX)
app.include_router(officer.router, prefix=API_PREFIX)
app.include_router(admin.router, prefix=API_PREFIX)
app.include_router(grievance.router, prefix=API_PREFIX)
app.include_router(notification.router, prefix=API_PREFIX)

_FRONTEND_DIR = Path(__file__).resolve().parent.parent / "Frontend"
if _FRONTEND_DIR.is_dir():
    app.mount("/portal", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")

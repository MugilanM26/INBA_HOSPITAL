from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .api.health import router as health_router
from .core.database import dispose_engine
from .modules.auth.router import router as auth_router
from .modules.billing.router import router as billing_router
from .modules.dashboard.router import router as dashboard_router
from .modules.patients.router import router as patients_router
from .modules.users.router import router as admin_router
from .web import mount_frontend

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    dispose_engine()


app = FastAPI(title="INBA Hospital API", version="1.0.0", lifespan=lifespan)
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(patients_router)
app.include_router(billing_router)
app.include_router(dashboard_router)
mount_frontend(app, REPOSITORY_ROOT / "frontend" / "dist")


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    if request.url.path == "/api/v1/auth/login":
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid authentication request"},
        )
    if (
        request.url.path == "/api/v1/admin/staff"
        and request.method == "POST"
    ):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid staff account request"},
        )
    if request.url.path.startswith("/api/v1/patients"):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid patient request"},
        )
    if request.url.path.startswith("/api/v1/billing"):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid billing request"},
        )
    return await request_validation_exception_handler(request, exc)

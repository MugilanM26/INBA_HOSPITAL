from fastapi import APIRouter
from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ..core.database import get_engine

router = APIRouter()


@router.get("/health")
def get_health() -> dict[str, str]:
    return {
        "status": "healthy",
        "application": "INBA Hospital API",
        "version": "1.0.0",
    }


@router.get("/health/db")
def get_database_health() -> dict[str, str]:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except (ValidationError, SQLAlchemyError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "unavailable", "database": "unavailable"},
        ) from None

    return {"status": "healthy", "database": "available"}

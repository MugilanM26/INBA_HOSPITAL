from typing import Annotated, TypeAlias

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from ...core.dependencies import get_current_user
from ...core.config import get_settings
from ...core.database import get_db_session
from ..users.models import User
from .constants import AUTH_COOKIE_NAME
from .schemas import AuthenticatedUser, LoginRequest
from .service import (
    AuthenticationUnavailableError,
    InvalidCredentialsError,
    login as authenticate_credentials,
    logout as revoke_session,
)

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
DatabaseSession: TypeAlias = Annotated[Session, Depends(get_db_session)]


def _authentication_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Authentication service is temporarily unavailable",
    )


@router.post("/login", response_model=AuthenticatedUser)
def login(
    payload: LoginRequest,
    response: Response,
    session: DatabaseSession,
) -> AuthenticatedUser:
    settings = get_settings()
    try:
        user, token, expires_at = authenticate_credentials(
            session,
            payload.username,
            payload.password.get_secret_value(),
        )
    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        ) from None
    except AuthenticationUnavailableError:
        raise _authentication_unavailable() from None

    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=settings.auth_session_ttl_minutes * 60,
        expires=expires_at,
        path="/",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return AuthenticatedUser.model_validate(user)


@router.get("/me", response_model=AuthenticatedUser)
def get_me(user: Annotated[User, Depends(get_current_user)]) -> AuthenticatedUser:
    return AuthenticatedUser.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    session: DatabaseSession,
    token: Annotated[str | None, Cookie(alias=AUTH_COOKIE_NAME)] = None,
) -> None:
    try:
        revoke_session(session, token)
    except AuthenticationUnavailableError:
        response.delete_cookie(
            key=AUTH_COOKIE_NAME,
            path="/",
            secure=get_settings().auth_cookie_secure,
            httponly=True,
            samesite="lax",
        )
        raise _authentication_unavailable() from None

    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        path="/",
        secure=get_settings().auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )

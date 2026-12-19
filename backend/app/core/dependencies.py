from typing import Annotated, TypeAlias

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .database import get_db_session
from ..modules.auth.constants import AUTH_COOKIE_NAME
from ..modules.auth.service import (
    AuthenticationUnavailableError,
    InvalidSessionError,
    authenticate_session,
)
from ..modules.users.models import User, UserRole
from ..modules.users.repository import has_active_permission

DatabaseSession: TypeAlias = Annotated[Session, Depends(get_db_session)]
SessionCookie: TypeAlias = Annotated[
    str | None,
    Cookie(alias=AUTH_COOKIE_NAME),
]


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
    )


def _unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Authorization service is temporarily unavailable",
    )


def get_current_user(session: DatabaseSession, token: SessionCookie = None) -> User:
    try:
        return authenticate_session(session, token)
    except InvalidSessionError:
        raise _unauthorized() from None
    except AuthenticationUnavailableError:
        raise _unavailable() from None


def require_authenticated_user(user: Annotated[User, Depends(get_current_user)]) -> User:
    return user


def require_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role is not UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required",
        )
    return user


ADMIN_ONLY_PERMISSION_CODES = frozenset(
    {
        "AUDIT_VIEW",
        "STAFF_VIEW",
        "STAFF_CREATE",
        "STAFF_UPDATE",
        "PERMISSIONS_MANAGE",
        "SETTINGS_MANAGE",
        "FINANCIAL_APPROVAL",
    }
)


def require_permission(permission_code: str):
    def permission_dependency(
        session: DatabaseSession,
        user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if user.role is UserRole.ADMIN:
            return user
        if permission_code in ADMIN_ONLY_PERMISSION_CODES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Permission denied",
            )
        try:
            if has_active_permission(session, user.id, permission_code):
                return user
        except SQLAlchemyError:
            session.rollback()
            raise _unavailable() from None
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission denied",
        )

    return permission_dependency

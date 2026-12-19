from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...core.security import (
    generate_session_token,
    hash_session_token,
    verify_password,
    verify_unknown_user_password,
)
from ..users.models import AuthSession, SecurityEvent, User
from . import repository


class InvalidCredentialsError(Exception):
    pass


class InvalidSessionError(Exception):
    pass


class AuthenticationUnavailableError(Exception):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _record_login_failure(session: Session) -> None:
    repository.append_security_event(
        session,
        SecurityEvent(
            event_type="auth.login_failed",
            event_metadata={"reason": "invalid_credentials"},
        ),
    )


def login(session: Session, username: str, password: str) -> tuple[User, str, datetime]:
    try:
        user = repository.find_user_by_username(session, username)
        password_matches = (
            verify_password(password, user.password_hash)
            if user is not None
            else False
        )
        if user is None:
            verify_unknown_user_password(password)

        if user is None or not password_matches or not user.is_active:
            _record_login_failure(session)
            session.commit()
            raise InvalidCredentialsError

        now = _utc_now()
        expires_at = now + timedelta(
            minutes=get_settings().auth_session_ttl_minutes,
        )
        token = generate_session_token()
        repository.add_session(
            session,
            AuthSession(
                user_id=user.id,
                token_hash=hash_session_token(token),
                created_at=now,
                expires_at=expires_at,
                last_activity_at=now,
            ),
        )
        repository.append_security_event(
            session,
            SecurityEvent(
                actor_user_id=user.id,
                target_user_id=user.id,
                event_type="auth.login_succeeded",
                event_metadata={},
            ),
        )
        session.commit()
        return user, token, expires_at
    except InvalidCredentialsError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise AuthenticationUnavailableError from None


def authenticate_session(session: Session, token: str | None) -> User:
    if not token:
        raise InvalidSessionError

    try:
        auth_session = repository.find_session_with_user(
            session,
            hash_session_token(token),
        )
        now = _utc_now()
        if (
            auth_session is None
            or auth_session.revoked_at is not None
            or _as_utc(auth_session.expires_at) <= now
            or not auth_session.user.is_active
        ):
            raise InvalidSessionError

        auth_session.last_activity_at = now
        session.commit()
        return auth_session.user
    except InvalidSessionError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise AuthenticationUnavailableError from None


def logout(session: Session, token: str | None) -> None:
    if not token:
        return

    try:
        auth_session = repository.find_session_with_user(
            session,
            hash_session_token(token),
        )
        if auth_session is None or auth_session.revoked_at is not None:
            return

        now = _utc_now()
        auth_session.revoked_at = now
        repository.append_security_event(
            session,
            SecurityEvent(
                actor_user_id=auth_session.user_id,
                target_user_id=auth_session.user_id,
                event_type="auth.logout",
                event_metadata={},
            ),
        )
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise AuthenticationUnavailableError from None

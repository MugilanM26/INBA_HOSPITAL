from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..users.models import AuthSession, SecurityEvent, User


def find_user_by_username(session: Session, username: str) -> User | None:
    return session.scalar(select(User).where(User.username == username))


def find_session_with_user(session: Session, token_hash: str) -> AuthSession | None:
    statement = (
        select(AuthSession)
        .options(joinedload(AuthSession.user))
        .where(AuthSession.token_hash == token_hash)
    )
    return session.scalar(statement)


def add_session(session: Session, auth_session: AuthSession) -> None:
    session.add(auth_session)


def append_security_event(session: Session, event: SecurityEvent) -> None:
    session.add(event)

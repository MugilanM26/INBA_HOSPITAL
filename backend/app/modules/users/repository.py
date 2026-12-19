from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .models import (
    AuthSession,
    Permission,
    SecurityEvent,
    User,
    UserPermission,
    UserRole,
)


def find_user_by_id(session: Session, user_id: UUID) -> User | None:
    return session.get(User, user_id)


def find_user_by_username(
    session: Session,
    username: str,
    *,
    lock: bool = False,
) -> User | None:
    statement = select(User).where(User.username == username)
    if lock:
        statement = statement.with_for_update()
    return session.scalar(statement)


def list_users(
    session: Session,
    *,
    limit: int,
    offset: int,
    is_active: bool | None,
    username: str | None = None,
) -> list[User]:
    statement = select(User).order_by(User.username).limit(limit).offset(offset)
    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))
    if username:
        statement = statement.where(User.username.ilike(f"%{username}%"))
    return list(session.scalars(statement))


def list_permissions(session: Session) -> list[Permission]:
    statement = select(Permission).order_by(Permission.module, Permission.code)
    return list(session.scalars(statement))


def find_permissions_by_codes(
    session: Session,
    permission_codes: set[str],
) -> list[Permission]:
    if not permission_codes:
        return []
    statement = select(Permission).where(
        Permission.code.in_(permission_codes),
        Permission.is_active.is_(True),
    )
    return list(session.scalars(statement))


def has_active_permission(
    session: Session,
    user_id: UUID,
    permission_code: str,
) -> bool:
    statement = (
        select(UserPermission.id)
        .join(Permission, UserPermission.permission_id == Permission.id)
        .join(User, UserPermission.user_id == User.id)
        .where(
            UserPermission.user_id == user_id,
            Permission.code == permission_code,
            Permission.is_active.is_(True),
            User.is_active.is_(True),
            User.role == UserRole.STAFF,
        )
        .limit(1)
    )
    return session.scalar(statement) is not None


def list_user_permission_codes(session: Session, user_id: UUID) -> list[str]:
    statement = (
        select(Permission.code)
        .join(UserPermission, UserPermission.permission_id == Permission.id)
        .where(UserPermission.user_id == user_id)
        .order_by(Permission.code)
    )
    return list(session.scalars(statement))


def set_user_permissions(
    session: Session,
    *,
    user_id: UUID,
    granting_user_id: UUID,
    permissions: list[Permission],
) -> None:
    session.execute(
        delete(UserPermission).where(UserPermission.user_id == user_id),
    )
    session.add_all(
        UserPermission(
            user_id=user_id,
            permission_id=permission.id,
            granted_by=granting_user_id,
        )
        for permission in permissions
    )


def revoke_user_sessions(
    session: Session,
    user_id: UUID,
    revoked_at: datetime,
) -> int:
    statement = (
        select(AuthSession)
        .where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
        )
        .with_for_update()
    )
    active_sessions = list(session.scalars(statement))
    for auth_session in active_sessions:
        auth_session.revoked_at = revoked_at
    return len(active_sessions)


def count_active_admins_for_update(session: Session) -> int:
    statement = (
        select(User.id)
        .where(User.role == UserRole.ADMIN, User.is_active.is_(True))
        .with_for_update()
    )
    return len(list(session.scalars(statement)))


def has_active_admin(session: Session) -> bool:
    statement = select(func.count()).select_from(User).where(
        User.role == UserRole.ADMIN,
        User.is_active.is_(True),
    )
    return bool(session.scalar(statement))


def add_security_event(session: Session, event: SecurityEvent) -> None:
    session.add(event)

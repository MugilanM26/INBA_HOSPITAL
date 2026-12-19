from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ...core.security import hash_password
from . import repository
from .models import Permission, SecurityEvent, User, UserRole


class UserNotFoundError(Exception):
    pass


class UsernameAlreadyExistsError(Exception):
    pass


class InvalidPermissionCodesError(Exception):
    pass


class LastActiveAdminError(Exception):
    pass


class AdminAccountNotFoundError(Exception):
    pass


class StaffManagementUnavailableError(Exception):
    pass


def _record_event(
    session: Session,
    *,
    actor_id: UUID,
    target_id: UUID,
    event_type: str,
    metadata: dict[str, object],
) -> None:
    repository.add_security_event(
        session,
        SecurityEvent(
            actor_user_id=actor_id,
            target_user_id=target_id,
            event_type=event_type,
            event_metadata=metadata,
        ),
    )


def _commit(session: Session) -> None:
    session.commit()


def create_staff(
    session: Session,
    *,
    actor: User,
    username: str,
    password: str,
) -> User:
    user = User(
        username=username,
        password_hash=hash_password(password),
        role=UserRole.STAFF,
        is_active=True,
    )
    try:
        session.add(user)
        session.flush()
        _record_event(
            session,
            actor_id=actor.id,
            target_id=user.id,
            event_type="admin.staff_created",
            metadata={"role": UserRole.STAFF.value},
        )
        _commit(session)
        return user
    except IntegrityError:
        session.rollback()
        raise UsernameAlreadyExistsError from None
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def list_staff(
    session: Session,
    *,
    limit: int,
    offset: int,
    is_active: bool | None,
    username: str | None = None,
) -> list[User]:
    try:
        return repository.list_users(
            session,
            limit=limit,
            offset=offset,
            is_active=is_active,
            username=username,
        )
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def get_staff(session: Session, user_id: UUID) -> User:
    try:
        user = repository.find_user_by_id(session, user_id)
        if user is None:
            raise UserNotFoundError
        return user
    except UserNotFoundError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def update_staff(
    session: Session,
    *,
    actor: User,
    user_id: UUID,
    username: str,
) -> User:
    try:
        user = repository.find_user_by_id(session, user_id)
        if user is None:
            raise UserNotFoundError
        old_username = user.username
        if old_username == username:
            return user
        user.username = username
        session.flush()
        _record_event(
            session,
            actor_id=actor.id,
            target_id=user.id,
            event_type="admin.staff_updated",
            metadata={
                "changed_fields": ["username"],
                "old_username": old_username,
                "new_username": username,
            },
        )
        _commit(session)
        return user
    except UserNotFoundError:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise UsernameAlreadyExistsError from None
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def deactivate_staff(session: Session, *, actor: User, user_id: UUID) -> User:
    try:
        user = repository.find_user_by_id(session, user_id)
        if user is None:
            raise UserNotFoundError
        if not user.is_active:
            return user
        if user.role is UserRole.ADMIN:
            active_admin_count = repository.count_active_admins_for_update(session)
            if active_admin_count <= 1:
                raise LastActiveAdminError

        now = datetime.now(timezone.utc)
        user.is_active = False
        revoked_count = repository.revoke_user_sessions(session, user.id, now)
        _record_event(
            session,
            actor_id=actor.id,
            target_id=user.id,
            event_type="admin.staff_deactivated",
            metadata={"revoked_sessions": revoked_count},
        )
        _commit(session)
        return user
    except (UserNotFoundError, LastActiveAdminError):
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def activate_staff(session: Session, *, actor: User, user_id: UUID) -> User:
    try:
        user = repository.find_user_by_id(session, user_id)
        if user is None:
            raise UserNotFoundError
        if user.is_active:
            return user
        user.is_active = True
        _record_event(
            session,
            actor_id=actor.id,
            target_id=user.id,
            event_type="admin.staff_activated",
            metadata={"role": user.role.value},
        )
        _commit(session)
        return user
    except UserNotFoundError:
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def list_permissions(session: Session) -> list[Permission]:
    try:
        return repository.list_permissions(session)
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def get_staff_permissions(session: Session, user_id: UUID) -> list[str]:
    try:
        user = repository.find_user_by_id(session, user_id)
        if user is None or user.role is not UserRole.STAFF:
            raise UserNotFoundError
        return repository.list_user_permission_codes(session, user_id)
    except UserNotFoundError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def replace_staff_permissions(
    session: Session,
    *,
    actor: User,
    user_id: UUID,
    permission_codes: list[str],
) -> list[str]:
    try:
        target = repository.find_user_by_id(session, user_id)
        if target is None or target.role is not UserRole.STAFF:
            raise UserNotFoundError
        old_codes = repository.list_user_permission_codes(session, user_id)
        new_code_set = set(permission_codes)
        permissions = repository.find_permissions_by_codes(session, new_code_set)
        if {permission.code for permission in permissions} != new_code_set:
            raise InvalidPermissionCodesError
        new_codes = sorted(new_code_set)
        if sorted(old_codes) == new_codes:
            return new_codes
        repository.set_user_permissions(
            session,
            user_id=target.id,
            granting_user_id=actor.id,
            permissions=permissions,
        )
        _record_event(
            session,
            actor_id=actor.id,
            target_id=target.id,
            event_type="admin.staff_permissions_updated",
            metadata={
                "old_permissions": sorted(old_codes),
                "new_permissions": new_codes,
            },
        )
        _commit(session)
        return new_codes
    except (UserNotFoundError, InvalidPermissionCodesError):
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def seed_permission_catalog(session: Session) -> int:
    from .permissions import PERMISSION_CATALOG

    try:
        existing = {
            permission.code: permission
            for permission in repository.list_permissions(session)
        }
        added = 0
        for definition in PERMISSION_CATALOG:
            permission = existing.get(definition.code)
            if permission is None:
                session.add(
                    Permission(
                        code=definition.code,
                        description=definition.description,
                        module=definition.module,
                        is_active=True,
                    )
                )
                added += 1
            else:
                permission.description = definition.description
                permission.module = definition.module
        _commit(session)
        return added
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def provision_initial_admin(
    session: Session,
    *,
    username: str,
    password: str,
) -> User:
    from sqlalchemy import text

    from .repository import has_active_admin

    try:
        if session.bind is not None and session.bind.dialect.name == "postgresql":
            session.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
        if has_active_admin(session):
            raise LastActiveAdminError
        user = User(
            username=username,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            is_active=True,
        )
        session.add(user)
        session.flush()
        _record_event(
            session,
            actor_id=user.id,
            target_id=user.id,
            event_type="admin.initial_admin_provisioned",
            metadata={},
        )
        _commit(session)
        return user
    except LastActiveAdminError:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise UsernameAlreadyExistsError from None
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None


def reset_admin_password(
    session: Session,
    *,
    username: str,
    password: str,
) -> int:
    try:
        user = repository.find_user_by_username(session, username, lock=True)
        if (
            user is None
            or user.role is not UserRole.ADMIN
            or not user.is_active
        ):
            raise AdminAccountNotFoundError

        user.password_hash = hash_password(password)
        user.updated_at = datetime.now(timezone.utc)
        revoked_sessions = repository.revoke_user_sessions(
            session,
            user.id,
            user.updated_at,
        )
        repository.add_security_event(
            session,
            SecurityEvent(
                actor_user_id=None,
                target_user_id=user.id,
                event_type="admin.password_reset",
                event_metadata={
                    "initiated_by": "local_cli",
                    "revoked_sessions": revoked_sessions,
                },
            ),
        )
        _commit(session)
        return revoked_sessions
    except AdminAccountNotFoundError:
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        raise StaffManagementUnavailableError from None

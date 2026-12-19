from typing import Annotated, TypeAlias
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...core.database import get_db_session
from ...core.dependencies import require_admin
from .models import User
from .schemas import (
    PermissionItem,
    StaffAccount,
    StaffCreateRequest,
    StaffPermissionAssignment,
    StaffPermissions,
    StaffUpdateRequest,
)
from .service import (
    InvalidPermissionCodesError,
    LastActiveAdminError,
    StaffManagementUnavailableError,
    UserNotFoundError,
    UsernameAlreadyExistsError,
    activate_staff,
    create_staff,
    deactivate_staff,
    get_staff,
    get_staff_permissions,
    list_permissions,
    list_staff,
    replace_staff_permissions,
    update_staff,
)

router = APIRouter(prefix="/api/v1/admin", tags=["administration"])
DatabaseSession: TypeAlias = Annotated[Session, Depends(get_db_session)]
Administrator: TypeAlias = Annotated[User, Depends(require_admin)]


def _account_not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Account not found")


def _service_unavailable() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Account service is temporarily unavailable",
    )


def _raise_service_error(error: Exception) -> None:
    if isinstance(error, UserNotFoundError):
        raise _account_not_found() from None
    if isinstance(error, UsernameAlreadyExistsError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username is unavailable",
        ) from None
    if isinstance(error, InvalidPermissionCodesError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="One or more permission codes are invalid",
        ) from None
    if isinstance(error, LastActiveAdminError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The last active administrator cannot be deactivated",
        ) from None
    if isinstance(error, StaffManagementUnavailableError):
        raise _service_unavailable() from None
    raise error


@router.post(
    "/staff",
    response_model=StaffAccount,
    status_code=status.HTTP_201_CREATED,
)
def create_staff_account(
    payload: StaffCreateRequest,
    session: DatabaseSession,
    actor: Administrator,
) -> StaffAccount:
    try:
        user = create_staff(
            session,
            actor=actor,
            username=payload.username,
            password=payload.password.get_secret_value(),
        )
    except (
        UsernameAlreadyExistsError,
        StaffManagementUnavailableError,
    ) as error:
        _raise_service_error(error)
    return StaffAccount.model_validate(user)


@router.get(
    "/staff",
    response_model=list[StaffAccount],
    dependencies=[Depends(require_admin)],
)
def get_staff_accounts(
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    is_active: bool | None = None,
    username: Annotated[str | None, Query(max_length=100)] = None,
) -> list[StaffAccount]:
    try:
        users = list_staff(
            session,
            limit=limit,
            offset=offset,
            is_active=is_active,
            username=username.strip() if username else None,
        )
    except StaffManagementUnavailableError as error:
        _raise_service_error(error)
    return [StaffAccount.model_validate(user) for user in users]


@router.get(
    "/staff/{user_id}",
    response_model=StaffAccount,
    dependencies=[Depends(require_admin)],
)
def get_staff_account(
    user_id: UUID,
    session: DatabaseSession,
) -> StaffAccount:
    try:
        user = get_staff(session, user_id)
    except UserNotFoundError as error:
        _raise_service_error(error)
    except StaffManagementUnavailableError as error:
        _raise_service_error(error)
    return StaffAccount.model_validate(user)


@router.patch("/staff/{user_id}", response_model=StaffAccount)
def update_staff_account(
    user_id: UUID,
    payload: StaffUpdateRequest,
    session: DatabaseSession,
    actor: Administrator,
) -> StaffAccount:
    try:
        user = update_staff(
            session,
            actor=actor,
            user_id=user_id,
            username=payload.username,
        )
    except (
        UserNotFoundError,
        UsernameAlreadyExistsError,
        StaffManagementUnavailableError,
    ) as error:
        _raise_service_error(error)
    return StaffAccount.model_validate(user)


@router.post("/staff/{user_id}/deactivate", response_model=StaffAccount)
def deactivate_staff_account(
    user_id: UUID,
    session: DatabaseSession,
    actor: Administrator,
) -> StaffAccount:
    try:
        user = deactivate_staff(session, actor=actor, user_id=user_id)
    except (
        UserNotFoundError,
        LastActiveAdminError,
        StaffManagementUnavailableError,
    ) as error:
        _raise_service_error(error)
    return StaffAccount.model_validate(user)


@router.post("/staff/{user_id}/activate", response_model=StaffAccount)
def activate_staff_account(
    user_id: UUID,
    session: DatabaseSession,
    actor: Administrator,
) -> StaffAccount:
    try:
        user = activate_staff(session, actor=actor, user_id=user_id)
    except (
        UserNotFoundError,
        StaffManagementUnavailableError,
    ) as error:
        _raise_service_error(error)
    return StaffAccount.model_validate(user)


@router.get(
    "/permissions",
    response_model=list[PermissionItem],
    dependencies=[Depends(require_admin)],
)
def get_permission_catalog(
    session: DatabaseSession,
) -> list[PermissionItem]:
    try:
        permissions = list_permissions(session)
    except StaffManagementUnavailableError as error:
        _raise_service_error(error)
    return [PermissionItem.model_validate(permission) for permission in permissions]


@router.get(
    "/staff/{user_id}/permissions",
    response_model=StaffPermissions,
    dependencies=[Depends(require_admin)],
)
def get_staff_permission_assignments(
    user_id: UUID,
    session: DatabaseSession,
) -> StaffPermissions:
    try:
        permission_codes = get_staff_permissions(session, user_id)
    except (
        UserNotFoundError,
        StaffManagementUnavailableError,
    ) as error:
        _raise_service_error(error)
    return StaffPermissions(user_id=user_id, permission_codes=permission_codes)


@router.put(
    "/staff/{user_id}/permissions",
    response_model=StaffPermissions,
)
def set_staff_permission_assignments(
    user_id: UUID,
    payload: StaffPermissionAssignment,
    session: DatabaseSession,
    actor: Administrator,
) -> StaffPermissions:
    try:
        permission_codes = replace_staff_permissions(
            session,
            actor=actor,
            user_id=user_id,
            permission_codes=payload.permission_codes,
        )
    except (
        UserNotFoundError,
        InvalidPermissionCodesError,
        StaffManagementUnavailableError,
    ) as error:
        _raise_service_error(error)
    return StaffPermissions(user_id=user_id, permission_codes=permission_codes)

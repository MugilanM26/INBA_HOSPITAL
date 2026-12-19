from datetime import datetime, timedelta, timezone
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from http.cookies import SimpleCookie
import unittest
from unittest.mock import patch
from uuid import uuid4

from argon2 import PasswordHasher
from fastapi import Depends, FastAPI
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import get_db_session
from backend.app.core.dependencies import require_permission
from backend.app.core.security import hash_password, hash_session_token, verify_password
from backend.app.db.base import Base
from backend.app.main import app
from backend.app.modules.auth.constants import AUTH_COOKIE_NAME
from backend.app.modules.users.models import (
    AuthSession,
    Permission,
    SecurityEvent,
    User,
    UserPermission,
    UserRole,
)
from backend.app.modules.users.permissions import PERMISSION_CATALOG
from backend.app.modules.users.service import (
    LastActiveAdminError,
    provision_initial_admin,
    seed_permission_catalog,
)
from backend.scripts import create_admin as create_admin_command
from backend.scripts import reset_admin_password as reset_admin_password_command
from tests.backend.asgi import request_json


permission_test_app = FastAPI()


@permission_test_app.get("/protected/patients")
def protected_patients(
    user: User = Depends(require_permission("PATIENT_VIEW")),
) -> dict[str, str]:
    return {"user_id": str(user.id)}


@permission_test_app.get("/protected/audit")
def protected_audit(
    user: User = Depends(require_permission("AUDIT_VIEW")),
) -> dict[str, str]:
    return {"user_id": str(user.id)}


class AdminAndPermissionEndpointTests(unittest.IsolatedAsyncioTestCase):
    password = "fictional-rbac-password-2026"

    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
        )
        self.password_hasher_patcher = patch(
            "backend.app.core.security.password_hasher",
            PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1),
        )
        self.password_hasher_patcher.start()
        with self.session_factory() as session:
            self.admin = User(
                username="rbac-admin",
                password_hash=hash_password(self.password),
                role=UserRole.ADMIN,
                is_active=True,
            )
            self.staff = User(
                username="rbac-staff",
                password_hash=hash_password(self.password),
                role=UserRole.STAFF,
                is_active=True,
            )
            session.add_all([self.admin, self.staff])
            session.commit()
            self.admin_id = self.admin.id
            self.staff_id = self.staff.id
            seed_permission_catalog(session)

        app.dependency_overrides[get_db_session] = self.get_database_session
        permission_test_app.dependency_overrides[get_db_session] = (
            self.get_database_session
        )

    def tearDown(self) -> None:
        app.dependency_overrides.pop(get_db_session, None)
        permission_test_app.dependency_overrides.pop(get_db_session, None)
        self.password_hasher_patcher.stop()
        from backend.app.core import security

        security._dummy_password_hash.cache_clear()
        self.engine.dispose()

    def get_database_session(self):
        with self.session_factory() as session:
            yield session

    def create_session_cookie(self, user_id) -> str:
        token = f"fictional-rbac-session-{uuid4()}"
        with self.session_factory() as session:
            session.add(
                AuthSession(
                    user_id=user_id,
                    token_hash=hash_session_token(token),
                    created_at=datetime.now(timezone.utc),
                    expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                    last_activity_at=datetime.now(timezone.utc),
                )
            )
            session.commit()
        return f"{AUTH_COOKIE_NAME}={token}"

    async def call_admin(
        self,
        path: str,
        *,
        method: str = "GET",
        cookie: str | None = None,
        body: dict[str, object] | None = None,
    ):
        headers = {"cookie": cookie} if cookie is not None else {}
        return await request_json(
            app,
            path,
            method=method,
            headers=headers,
            body=body,
        )

    async def test_admin_endpoints_require_valid_admin_session(self) -> None:
        status_code, _ = await self.call_admin("/api/v1/admin/staff")
        self.assertEqual(status_code, 401)

        staff_cookie = self.create_session_cookie(self.staff_id)
        status_code, _ = await self.call_admin(
            "/api/v1/admin/staff",
            cookie=staff_cookie,
        )
        self.assertEqual(status_code, 403)

        admin_cookie = self.create_session_cookie(self.admin_id)
        status_code, _ = await self.call_admin(
            "/api/v1/admin/staff",
            cookie=admin_cookie,
        )
        self.assertEqual(status_code, 200)

    async def test_permission_dependency_is_default_deny_and_checks_grants_live(self) -> None:
        status_code, _ = await request_json(permission_test_app, "/protected/patients")
        self.assertEqual(status_code, 401)

        staff_cookie = self.create_session_cookie(self.staff_id)
        status_code, _ = await request_json(
            permission_test_app,
            "/protected/patients",
            headers={"cookie": staff_cookie},
        )
        self.assertEqual(status_code, 403)

        admin_cookie = self.create_session_cookie(self.admin_id)
        status_code, admin_body = await request_json(
            permission_test_app,
            "/protected/patients",
            headers={"cookie": admin_cookie},
        )
        self.assertEqual(status_code, 200)
        self.assertEqual(admin_body["user_id"], str(self.admin_id))

        with self.session_factory() as session:
            permission = session.scalar(
                select(Permission).where(Permission.code == "PATIENT_VIEW")
            )
            session.add(
                UserPermission(
                    user_id=self.staff_id,
                    permission_id=permission.id,
                    granted_by=self.admin_id,
                )
            )
            session.commit()

        status_code, _ = await request_json(
            permission_test_app,
            "/protected/patients",
            headers={"cookie": staff_cookie},
        )
        self.assertEqual(status_code, 200)

        with self.session_factory() as session:
            session.query(UserPermission).filter_by(user_id=self.staff_id).delete()
            session.commit()
        status_code, _ = await request_json(
            permission_test_app,
            "/protected/patients",
            headers={"cookie": staff_cookie},
        )
        self.assertEqual(status_code, 403)

    async def test_admin_only_permission_cannot_be_granted_to_staff(self) -> None:
        staff_cookie = self.create_session_cookie(self.staff_id)
        with self.session_factory() as session:
            permission = session.scalar(
                select(Permission).where(Permission.code == "AUDIT_VIEW")
            )
            session.add(
                UserPermission(
                    user_id=self.staff_id,
                    permission_id=permission.id,
                    granted_by=self.admin_id,
                )
            )
            session.commit()

        status_code, _ = await request_json(
            permission_test_app,
            "/protected/audit",
            headers={"cookie": staff_cookie},
        )
        self.assertEqual(status_code, 403)

    async def test_permission_lookup_failure_fails_closed(self) -> None:
        staff_cookie = self.create_session_cookie(self.staff_id)
        with patch(
            "backend.app.core.dependencies.has_active_permission",
            side_effect=OperationalError(
                "SELECT user_permissions",
                {},
                RuntimeError("private database details"),
            ),
        ):
            status_code, body = await request_json(
                permission_test_app,
                "/protected/patients",
                headers={"cookie": staff_cookie},
            )
        self.assertEqual(status_code, 503)
        self.assertNotIn("private database details", str(body))

    async def test_staff_cannot_create_accounts_assign_permissions_or_change_roles(self) -> None:
        staff_cookie = self.create_session_cookie(self.staff_id)
        status_code, _ = await self.call_admin(
            "/api/v1/admin/staff",
            method="POST",
            cookie=staff_cookie,
            body={"username": "should-not-exist", "password": self.password},
        )
        self.assertEqual(status_code, 403)
        status_code, _ = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}/permissions",
            method="PUT",
            cookie=staff_cookie,
            body={"permission_codes": ["PATIENT_VIEW"]},
        )
        self.assertEqual(status_code, 403)
        status_code, _ = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}",
            method="PATCH",
            cookie=staff_cookie,
            body={"username": "elevated", "role": "ADMIN"},
        )
        self.assertEqual(status_code, 403)

        admin_cookie = self.create_session_cookie(self.admin_id)
        status_code, body = await self.call_admin(
            "/api/v1/admin/staff",
            method="POST",
            cookie=admin_cookie,
            body={
                "username": "attempt-admin",
                "password": self.password,
                "role": "ADMIN",
            },
        )
        self.assertEqual(status_code, 422)
        self.assertNotIn(self.password, str(body))
        status_code, _ = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}",
            method="PATCH",
            cookie=admin_cookie,
            body={"username": "attempted-role-change", "role": "ADMIN"},
        )
        self.assertEqual(status_code, 422)
        invalid_password = "short"
        status_code, body = await self.call_admin(
            "/api/v1/admin/staff",
            method="POST",
            cookie=admin_cookie,
            body={"username": "bad-password-user", "password": invalid_password},
        )
        self.assertEqual(status_code, 422)
        self.assertNotIn(invalid_password, str(body))
        with self.session_factory() as session:
            self.assertIsNone(
                session.scalar(
                    select(User).where(User.username == "attempt-admin"),
                )
            )

    async def test_staff_creation_hashes_password_and_returns_safe_account(self) -> None:
        admin_cookie = self.create_session_cookie(self.admin_id)
        status_code, body = await self.call_admin(
            "/api/v1/admin/staff",
            method="POST",
            cookie=admin_cookie,
            body={"username": "new-fictional-staff", "password": self.password},
        )
        self.assertEqual(status_code, 201)
        self.assertEqual(body["role"], "STAFF")
        self.assertNotIn("password_hash", body)
        self.assertNotIn(self.password, str(body))
        with self.session_factory() as session:
            created = session.scalar(
                select(User).where(User.username == "new-fictional-staff"),
            )
            self.assertEqual(created.role, UserRole.STAFF)
            self.assertNotEqual(created.password_hash, self.password)
            self.assertTrue(created.password_hash.startswith("$argon2id$"))
            events = list(session.scalars(select(SecurityEvent)))
            self.assertEqual(events[-1].event_type, "admin.staff_created")
            self.assertNotIn(self.password, str(events[-1].event_metadata))

    async def test_admin_can_assign_permissions_and_changes_apply_immediately(self) -> None:
        admin_cookie = self.create_session_cookie(self.admin_id)
        staff_cookie = self.create_session_cookie(self.staff_id)

        status_code, body = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}/permissions",
            method="PUT",
            cookie=admin_cookie,
            body={"permission_codes": ["PATIENT_VIEW"]},
        )
        self.assertEqual(status_code, 200)
        self.assertEqual(body["permission_codes"], ["PATIENT_VIEW"])
        status_code, _ = await request_json(
            permission_test_app,
            "/protected/patients",
            headers={"cookie": staff_cookie},
        )
        self.assertEqual(status_code, 200)

        status_code, _ = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}/permissions",
            method="PUT",
            cookie=admin_cookie,
            body={"permission_codes": []},
        )
        self.assertEqual(status_code, 200)
        status_code, _ = await request_json(
            permission_test_app,
            "/protected/patients",
            headers={"cookie": staff_cookie},
        )
        self.assertEqual(status_code, 403)

        status_code, body = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}/permissions",
            method="PUT",
            cookie=admin_cookie,
            body={"permission_codes": ["NOT_A_PERMISSION"]},
        )
        self.assertEqual(status_code, 422)
        self.assertEqual(
            body,
            {"detail": "One or more permission codes are invalid"},
        )
        status_code, _ = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}/permissions",
            method="PUT",
            cookie=admin_cookie,
            body={"permission_codes": ["PATIENT_VIEW", "PATIENT_VIEW"]},
        )
        self.assertEqual(status_code, 422)

        with self.session_factory() as session:
            events = list(
                session.scalars(
                    select(SecurityEvent).where(
                        SecurityEvent.event_type
                        == "admin.staff_permissions_updated"
                    )
                )
            )
            self.assertEqual(len(events), 2)
            self.assertEqual(events[-1].event_metadata["old_permissions"], ["PATIENT_VIEW"])
            self.assertEqual(events[-1].event_metadata["new_permissions"], [])

    async def test_deactivation_revokes_sessions_and_denies_existing_cookie(self) -> None:
        admin_cookie = self.create_session_cookie(self.admin_id)
        staff_cookie = self.create_session_cookie(self.staff_id)
        raw_token = SimpleCookie()
        raw_token.load(staff_cookie)
        raw_token_value = raw_token[AUTH_COOKIE_NAME].value

        status_code, body = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}/deactivate",
            method="POST",
            cookie=admin_cookie,
        )
        self.assertEqual(status_code, 200)
        self.assertFalse(body["is_active"])
        status_code, _ = await request_json(
            app,
            "/api/v1/auth/me",
            headers={"cookie": staff_cookie},
        )
        self.assertEqual(status_code, 401)

        with self.session_factory() as session:
            auth_session = session.scalar(
                select(AuthSession).where(
                    AuthSession.token_hash == hash_session_token(raw_token_value),
                )
            )
            self.assertIsNotNone(auth_session.revoked_at)
            event = session.scalar(
                select(SecurityEvent).where(
                    SecurityEvent.event_type == "admin.staff_deactivated",
                )
            )
            self.assertEqual(event.event_metadata["revoked_sessions"], 1)
            self.assertNotIn(raw_token_value, str(event.event_metadata))
            self.assertNotIn(self.password, str(event.event_metadata))

        status_code, _ = await self.call_admin(
            f"/api/v1/admin/staff/{self.staff_id}/activate",
            method="POST",
            cookie=admin_cookie,
        )
        self.assertEqual(status_code, 200)

    async def test_last_active_admin_cannot_be_deactivated(self) -> None:
        admin_cookie = self.create_session_cookie(self.admin_id)
        status_code, body = await self.call_admin(
            f"/api/v1/admin/staff/{self.admin_id}/deactivate",
            method="POST",
            cookie=admin_cookie,
        )
        self.assertEqual(status_code, 409)
        self.assertEqual(
            body,
            {"detail": "The last active administrator cannot be deactivated"},
        )
        with self.session_factory() as session:
            admin = session.get(User, self.admin_id)
            self.assertTrue(admin.is_active)


class PermissionCatalogAndProvisioningTests(unittest.TestCase):
    password = "fictional-initial-admin-password"

    def setUp(self) -> None:
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
        )
        self.password_hasher_patcher = patch(
            "backend.app.core.security.password_hasher",
            PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1),
        )
        self.password_hasher_patcher.start()

    def tearDown(self) -> None:
        self.password_hasher_patcher.stop()
        from backend.app.core import security

        security._dummy_password_hash.cache_clear()
        self.engine.dispose()

    def test_permission_catalog_initialization_is_idempotent(self) -> None:
        with self.session_factory() as session:
            first_added = seed_permission_catalog(session)
            patient_view = session.scalar(
                select(Permission).where(Permission.code == "PATIENT_VIEW"),
            )
            patient_view.is_active = False
            session.commit()
            second_added = seed_permission_catalog(session)
            permissions = list(session.scalars(select(Permission)))
        self.assertEqual(first_added, len(PERMISSION_CATALOG))
        self.assertEqual(second_added, 0)
        self.assertEqual(len(permissions), len(PERMISSION_CATALOG))
        self.assertEqual(
            {permission.code for permission in permissions},
            {definition.code for definition in PERMISSION_CATALOG},
        )
        self.assertFalse(
            next(
                permission.is_active
                for permission in permissions
                if permission.code == "PATIENT_VIEW"
            )
        )

    def test_provisioning_creates_one_admin_and_refuses_a_second_active_admin(self) -> None:
        with self.session_factory() as session:
            first = provision_initial_admin(
                session,
                username="first-bootstrap-admin",
                password=self.password,
            )
            self.assertEqual(first.role, UserRole.ADMIN)
            self.assertNotEqual(first.password_hash, self.password)
            self.assertTrue(first.password_hash.startswith("$argon2id$"))
            event = session.scalar(select(SecurityEvent))
            self.assertEqual(event.event_type, "admin.initial_admin_provisioned")
            self.assertNotIn(self.password, str(event.event_metadata))
            with self.assertRaises(LastActiveAdminError):
                provision_initial_admin(
                    session,
                    username="second-bootstrap-admin",
                    password=self.password,
                )
            admins = list(
                session.scalars(select(User).where(User.role == UserRole.ADMIN)),
            )
        self.assertEqual([user.username for user in admins], ["first-bootstrap-admin"])

    def test_interactive_admin_command_hides_password_and_creates_account(self) -> None:
        output = StringIO()
        with (
            patch("builtins.input", return_value="interactive-admin"),
            patch(
                "getpass.getpass",
                side_effect=[self.password, self.password],
            ) as hidden_prompt,
            patch(
                "backend.scripts.create_admin.get_session_factory",
                return_value=self.session_factory,
            ),
            redirect_stdout(output),
        ):
            result = create_admin_command.main()
        self.assertEqual(result, 0)
        self.assertEqual(hidden_prompt.call_count, 2)
        self.assertNotIn(self.password, output.getvalue())
        with self.session_factory() as session:
            user = session.scalar(
                select(User).where(User.username == "interactive-admin"),
            )
            self.assertEqual(user.role, UserRole.ADMIN)
            self.assertNotEqual(user.password_hash, self.password)

    def test_interactive_admin_command_refuses_existing_active_admin(self) -> None:
        with self.session_factory() as session:
            session.add(
                User(
                    username="already-provisioned-admin",
                    password_hash=hash_password(self.password),
                    role=UserRole.ADMIN,
                    is_active=True,
                )
            )
            session.commit()

        errors = StringIO()
        with (
            patch("builtins.input", return_value="second-admin"),
            patch(
                "getpass.getpass",
                side_effect=[self.password, self.password],
            ),
            patch(
                "backend.scripts.create_admin.get_session_factory",
                return_value=self.session_factory,
            ),
            redirect_stderr(errors),
        ):
            result = create_admin_command.main()
        self.assertEqual(result, 1)
        self.assertIn("active ADMIN already exists", errors.getvalue())

    def test_reset_admin_password_hashes_password_revokes_sessions_and_audits(self) -> None:
        old_password = self.password
        new_password = "fictional-reset-admin-password"
        with self.session_factory() as session:
            admin = User(
                username="reset-target-admin",
                password_hash=hash_password(old_password),
                role=UserRole.ADMIN,
                is_active=True,
            )
            session.add(admin)
            session.flush()
            admin_id = admin.id
            session.add(
                AuthSession(
                    user_id=admin.id,
                    token_hash=hash_session_token("fictional-existing-session"),
                    created_at=datetime.now(timezone.utc),
                    expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                    last_activity_at=datetime.now(timezone.utc),
                )
            )
            session.commit()

        output = StringIO()
        errors = StringIO()
        with (
            patch(
                "builtins.input",
                side_effect=["reset-target-admin", "reset-target-admin"],
            ),
            patch(
                "getpass.getpass",
                side_effect=[new_password, new_password],
            ) as hidden_prompt,
            patch(
                "backend.scripts.reset_admin_password.get_session_factory",
                return_value=self.session_factory,
            ),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            result = reset_admin_password_command.main()

        self.assertEqual(result, 0, errors.getvalue())
        self.assertEqual(hidden_prompt.call_count, 2)
        self.assertNotIn(new_password, output.getvalue())
        with self.session_factory() as session:
            admin = session.get(User, admin_id)
            auth_session = session.scalar(select(AuthSession))
            audit_event = session.scalar(
                select(SecurityEvent).where(
                    SecurityEvent.event_type == "admin.password_reset"
                )
            )
        self.assertTrue(verify_password(new_password, admin.password_hash))
        self.assertFalse(verify_password(old_password, admin.password_hash))
        self.assertIsNotNone(auth_session.revoked_at)
        self.assertIsNone(audit_event.actor_user_id)
        self.assertEqual(audit_event.target_user_id, admin_id)
        self.assertEqual(audit_event.event_metadata["revoked_sessions"], 1)
        self.assertNotIn(new_password, str(audit_event.event_metadata))

    def test_reset_command_refuses_staff_account(self) -> None:
        errors = StringIO()
        with (
            patch(
                "builtins.input",
                side_effect=["rbac-staff", "rbac-staff"],
            ),
            patch(
                "getpass.getpass",
                side_effect=["fictional-new-password", "fictional-new-password"],
            ),
            patch(
                "backend.scripts.reset_admin_password.get_session_factory",
                return_value=self.session_factory,
            ),
            redirect_stderr(errors),
        ):
            with self.session_factory() as session:
                session.add(
                    User(
                        username="rbac-staff",
                        password_hash=hash_password(self.password),
                        role=UserRole.STAFF,
                        is_active=True,
                    )
                )
                session.commit()
            result = reset_admin_password_command.main()

        self.assertEqual(result, 1)
        self.assertIn("Active ADMIN account not found", errors.getvalue())
        with self.session_factory() as session:
            staff = session.scalar(select(User).where(User.username == "rbac-staff"))
            events = list(
                session.scalars(
                    select(SecurityEvent).where(
                        SecurityEvent.event_type == "admin.password_reset"
                    )
                )
            )
        self.assertTrue(verify_password(self.password, staff.password_hash))
        self.assertEqual(events, [])

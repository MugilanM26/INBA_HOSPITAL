import unittest
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from backend.app.db.base import Base
from backend.app.db.models import (
    AuthSession,
    Permission,
    SecurityEvent,
    User,
    UserPermission,
    UserRole,
    metadata,
)


class AuthModelMetadataTests(unittest.TestCase):
    def test_auth_tables_are_registered_in_shared_metadata(self) -> None:
        self.assertEqual(
            {
                "users",
                "permissions",
                "user_permissions",
                "sessions",
                "security_events",
                "patients",
                "invoice_sequences",
                "invoices",
                "invoice_items",
                "payments",
                "refunds",
                "credit_notes",
            },
            set(metadata.tables),
        )

    def test_timestamp_columns_are_timezone_aware(self) -> None:
        timestamp_columns = (
            User.__table__.c.created_at,
            User.__table__.c.updated_at,
            UserPermission.__table__.c.granted_at,
            AuthSession.__table__.c.created_at,
            AuthSession.__table__.c.expires_at,
            AuthSession.__table__.c.revoked_at,
            AuthSession.__table__.c.last_activity_at,
            SecurityEvent.__table__.c.created_at,
        )
        self.assertTrue(all(column.type.timezone for column in timestamp_columns))

    def test_primary_keys_use_uuid_types(self) -> None:
        for table_name in (
            "users",
            "permissions",
            "user_permissions",
            "sessions",
            "security_events",
            "patients",
            "invoices",
            "invoice_items",
            "payments",
            "refunds",
            "credit_notes",
        ):
            with self.subTest(table=table_name):
                primary_key = metadata.tables[table_name].c.id
                self.assertIs(primary_key.type.python_type, UUID)
        self.assertTrue(metadata.tables["invoice_sequences"].c.period_key.primary_key)

    def test_auth_foreign_keys_are_declared(self) -> None:
        self.assertEqual(
            {
                ("user_id", "users.id"),
                ("permission_id", "permissions.id"),
                ("granted_by", "users.id"),
            },
            {
                (foreign_key.parent.name, str(foreign_key.column))
                for foreign_key in UserPermission.__table__.foreign_keys
            },
        )
        self.assertEqual(
            {("user_id", "users.id")},
            {
                (foreign_key.parent.name, str(foreign_key.column))
                for foreign_key in AuthSession.__table__.foreign_keys
            },
        )
        self.assertEqual(
            {
                ("actor_user_id", "users.id"),
                ("target_user_id", "users.id"),
            },
            {
                (foreign_key.parent.name, str(foreign_key.column))
                for foreign_key in SecurityEvent.__table__.foreign_keys
            },
        )

    def test_session_uses_token_hash_and_has_expiry_revocation_columns(self) -> None:
        columns = AuthSession.__table__.c
        self.assertIn("token_hash", columns)
        self.assertNotIn("token", columns)
        self.assertEqual(64, columns.token_hash.type.length)
        self.assertTrue(columns.token_hash.unique)
        self.assertTrue(
            {"created_at", "expires_at", "revoked_at", "last_activity_at"}
            <= set(columns.keys())
        )


class AuthModelConstraintTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite+pysqlite:///:memory:")

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _record) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(self.engine)
        self.session = Session(self.engine)

    def tearDown(self) -> None:
        self.session.close()
        self.engine.dispose()

    def add_user(self, username: str, role: UserRole = UserRole.STAFF) -> User:
        user = User(username=username, password_hash="test-hash", role=role)
        self.session.add(user)
        self.session.flush()
        return user

    def test_only_admin_and_staff_roles_are_accepted_by_database(self) -> None:
        self.add_user("admin", UserRole.ADMIN)
        self.add_user("staff", UserRole.STAFF)
        self.session.commit()

        with self.assertRaises((StatementError, IntegrityError)):
            self.session.add(
                User(username="unsupported", password_hash="placeholder", role="DOCTOR")
            )
            self.session.flush()
        self.session.rollback()

        role_check = next(
            constraint
            for constraint in User.__table__.constraints
            if constraint.name == "ck_users_role"
        )
        self.assertEqual(16, User.__table__.c.role.type.length)
        self.assertIn("'ADMIN'", str(role_check.sqltext))
        self.assertIn("'STAFF'", str(role_check.sqltext))
        self.assertNotIn("DOCTOR", str(role_check.sqltext))

    def test_username_and_permission_code_are_unique(self) -> None:
        self.add_user("same-name")
        self.session.commit()
        self.session.add(
            User(
                username="same-name",
                password_hash="another-hash",
                role=UserRole.STAFF,
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.flush()
        self.session.rollback()

        permission = Permission(
            code="patients.read",
            description="Read patient records",
            module="patients",
        )
        self.session.add(permission)
        self.session.commit()
        self.session.add(
            Permission(
                code="patients.read",
                description="Duplicate permission",
                module="patients",
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.flush()
        self.session.rollback()

    def test_duplicate_user_permission_grant_is_rejected(self) -> None:
        admin = self.add_user("admin", UserRole.ADMIN)
        staff = self.add_user("staff")
        permission = Permission(
            code="opd.visit.read",
            description="Read OPD visits",
            module="opd",
        )
        self.session.add(permission)
        self.session.flush()
        grant = UserPermission(
            user_id=staff.id,
            permission_id=permission.id,
            granted_by=admin.id,
        )
        self.session.add(grant)
        self.session.commit()

        self.session.add(
            UserPermission(
                user_id=staff.id,
                permission_id=permission.id,
                granted_by=admin.id,
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.flush()
        self.session.rollback()

    def test_foreign_keys_reject_missing_user_and_permission(self) -> None:
        permission = Permission(
            code="billing.read",
            description="Read billing records",
            module="billing",
        )
        self.session.add(permission)
        self.session.flush()

        self.session.add(
            UserPermission(
                user_id=uuid4(),
                permission_id=permission.id,
                granted_by=uuid4(),
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.flush()
        self.session.rollback()

        user = self.add_user("user-with-session")
        self.session.flush()
        self.session.add(
            AuthSession(
                user_id=uuid4(),
                token_hash="a" * 64,
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.flush()
        self.session.rollback()

        self.session.add(
            SecurityEvent(
                actor_user_id=user.id,
                event_type="test",
                target_user_id=uuid4(),
            )
        )
        with self.assertRaises(IntegrityError):
            self.session.flush()

    def test_database_contains_expected_tables_and_indexes(self) -> None:
        inspector = inspect(self.engine)
        self.assertEqual(
            {
                "users",
                "permissions",
                "user_permissions",
                "sessions",
                "security_events",
                "patients",
                "invoices",
                "invoice_items",
                "invoice_sequences",
                "payments",
                "refunds",
                "credit_notes",
            },
            set(inspector.get_table_names()),
        )
        self.assertIn(
            "ix_sessions_expires_at",
            {index["name"] for index in inspector.get_indexes("sessions")},
        )
        self.assertIn(
            "ix_security_events_created_at",
            {index["name"] for index in inspector.get_indexes("security_events")},
        )

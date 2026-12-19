from datetime import datetime, timedelta, timezone
from http.cookies import SimpleCookie
import unittest
from unittest.mock import patch

from argon2 import PasswordHasher
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import Settings
from backend.app.core.database import get_db_session
from backend.app.core.security import (
    hash_password,
    hash_session_token,
    verify_password,
)
from backend.app.db.base import Base
from backend.app.main import app
from backend.app.modules.auth.router import AUTH_COOKIE_NAME
from backend.app.modules.users.models import (
    AuthSession,
    SecurityEvent,
    User,
    UserRole,
)
from tests.backend.asgi import request_json, request_response


class PasswordSecurityTests(unittest.TestCase):
    def test_argon2id_hash_verifies_password_without_storing_plaintext(self) -> None:
        password = "fictional-test-password-2026"
        password_hash = hash_password(password)

        self.assertTrue(password_hash.startswith("$argon2id$"))
        self.assertTrue(verify_password(password, password_hash))
        self.assertFalse(verify_password("incorrect-password", password_hash))
        self.assertNotEqual(password, password_hash)

    def test_malformed_password_hash_fails_closed(self) -> None:
        self.assertFalse(verify_password("any-password", "not-a-password-hash"))

    def test_password_hashing_rejects_too_short_password(self) -> None:
        with self.assertRaises(ValueError):
            hash_password("short")


class AuthenticationEndpointTests(unittest.IsolatedAsyncioTestCase):
    password = "fictional-test-password-2026"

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
            self.user = User(
                username="fictional-admin",
                password_hash=hash_password(self.password),
                role=UserRole.ADMIN,
                is_active=True,
            )
            session.add(self.user)
            session.commit()
            self.user_id = self.user.id

        app.dependency_overrides[get_db_session] = self.get_database_session
        test_settings = Settings(
            _env_file=None,
            database_url=(
                "postgresql+psycopg://test:placeholder@localhost/"
                "inba_hospital_dev"
            ),
            auth_session_ttl_minutes=30,
            auth_cookie_secure=True,
        )
        self.settings_patcher = patch(
            "backend.app.modules.auth.router.get_settings",
            return_value=test_settings,
        )
        self.service_settings_patcher = patch(
            "backend.app.modules.auth.service.get_settings",
            return_value=test_settings,
        )
        self.settings_patcher.start()
        self.service_settings_patcher.start()

    def tearDown(self) -> None:
        app.dependency_overrides.pop(get_db_session, None)
        self.settings_patcher.stop()
        self.service_settings_patcher.stop()
        self.password_hasher_patcher.stop()
        from backend.app.core import security

        security._dummy_password_hash.cache_clear()
        self.engine.dispose()

    def get_database_session(self):
        with self.session_factory() as session:
            yield session

    async def login(
        self,
        username: str = "fictional-admin",
        password: str | None = None,
    ):
        return await request_response(
            app,
            "/api/v1/auth/login",
            method="POST",
            body={
                "username": username,
                "password": self.password if password is None else password,
            },
        )

    @staticmethod
    def cookie_value(set_cookie: str) -> str:
        cookie = SimpleCookie()
        cookie.load(set_cookie)
        return cookie[AUTH_COOKIE_NAME].value

    async def test_successful_login_sets_secure_cookie_and_safe_response(self) -> None:
        status_code, body, headers = await self.login()

        self.assertEqual(status_code, 200)
        self.assertEqual(
            body,
            {
                "id": str(self.user_id),
                "username": "fictional-admin",
                "role": "ADMIN",
                "is_active": True,
            },
        )
        self.assertNotIn("password_hash", body)
        self.assertNotIn("token_hash", body)
        set_cookie = headers["set-cookie"]
        self.assertIn("httponly", set_cookie.lower())
        self.assertIn("secure", set_cookie.lower())
        self.assertIn("samesite=lax", set_cookie.lower())
        raw_token = self.cookie_value(set_cookie)

        with self.session_factory() as session:
            stored_session = session.scalar(select(AuthSession))
            self.assertIsNotNone(stored_session)
            self.assertEqual(stored_session.token_hash, hash_session_token(raw_token))
            self.assertNotEqual(stored_session.token_hash, raw_token)
            self.assertGreater(stored_session.expires_at, stored_session.created_at)
            self.assertLessEqual(
                stored_session.expires_at - stored_session.created_at,
                timedelta(minutes=30, seconds=1),
            )
            stored_user = session.get(User, self.user_id)
            self.assertNotEqual(stored_user.password_hash, self.password)
            events = list(session.scalars(select(SecurityEvent)))
            self.assertEqual([event.event_type for event in events], ["auth.login_succeeded"])
            self.assertNotIn(self.password, str(events[0].event_metadata))
            self.assertNotIn(raw_token, str(events[0].event_metadata))

    async def test_invalid_username_and_password_have_generic_error(self) -> None:
        unknown_status, unknown_body, _ = await self.login(
            username="no-such-fictional-user",
        )
        invalid_status, invalid_body, _ = await self.login(password="incorrect")

        self.assertEqual(unknown_status, 401)
        self.assertEqual(invalid_status, 401)
        self.assertEqual(unknown_body, invalid_body)
        self.assertEqual(unknown_body, {"detail": "Invalid username or password"})
        self.assertNotIn(self.password, str(unknown_body))

    async def test_inactive_user_is_rejected(self) -> None:
        with self.session_factory() as session:
            session.add(
                User(
                    username="inactive-fictional-user",
                    password_hash=hash_password(self.password),
                    role=UserRole.STAFF,
                    is_active=False,
                )
            )
            session.commit()

        status_code, body, _ = await self.login("inactive-fictional-user")
        self.assertEqual(status_code, 401)
        self.assertEqual(body, {"detail": "Invalid username or password"})

    async def test_login_validation_does_not_echo_password(self) -> None:
        secret_input = "do-not-echo-this-password"
        status_code, body = await request_json(
            app,
            "/api/v1/auth/login",
            method="POST",
            body={"username": "", "password": secret_input},
        )

        self.assertEqual(status_code, 422)
        self.assertNotIn(secret_input, str(body))
        self.assertEqual(body, {"detail": "Invalid authentication request"})

    async def test_me_accepts_valid_session_and_returns_only_safe_fields(self) -> None:
        _, _, headers = await self.login()
        raw_token = self.cookie_value(headers["set-cookie"])

        status_code, body = await request_json(
            app,
            "/api/v1/auth/me",
            headers={"cookie": f"{AUTH_COOKIE_NAME}={raw_token}"},
        )

        self.assertEqual(status_code, 200)
        self.assertEqual(body["id"], str(self.user_id))
        self.assertEqual(body["username"], "fictional-admin")
        self.assertEqual(body["role"], "ADMIN")
        self.assertTrue(body["is_active"])
        self.assertNotIn("password_hash", body)
        self.assertNotIn("token_hash", body)

    async def test_me_rejects_missing_and_invalid_sessions(self) -> None:
        for headers in ({}, {"cookie": f"{AUTH_COOKIE_NAME}=invalid-token"}):
            with self.subTest(headers=headers):
                status_code, body = await request_json(
                    app,
                    "/api/v1/auth/me",
                    headers=headers,
                )
                self.assertEqual(status_code, 401)
                self.assertEqual(body, {"detail": "Authentication required"})

    async def test_me_rejects_expired_and_revoked_sessions(self) -> None:
        for revoked in (False, True):
            with self.subTest(revoked=revoked):
                token = f"fictional-token-{revoked}"
                with self.session_factory() as session:
                    session.add(
                        AuthSession(
                            user_id=self.user_id,
                            token_hash=hash_session_token(token),
                            created_at=datetime.now(timezone.utc) - timedelta(hours=2),
                            expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
                            revoked_at=(
                                datetime.now(timezone.utc) - timedelta(minutes=30)
                                if revoked
                                else None
                            ),
                            last_activity_at=(
                                datetime.now(timezone.utc) - timedelta(hours=2)
                            ),
                        )
                    )
                    session.commit()

                status_code, _ = await request_json(
                    app,
                    "/api/v1/auth/me",
                    headers={"cookie": f"{AUTH_COOKIE_NAME}={token}"},
                )
                self.assertEqual(status_code, 401)

    async def test_me_rejects_session_for_inactive_user(self) -> None:
        token = "session-for-disabled-fictional-user"
        with self.session_factory() as session:
            user = session.get(User, self.user_id)
            user.is_active = False
            session.add(
                AuthSession(
                    user_id=self.user_id,
                    token_hash=hash_session_token(token),
                    expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                )
            )
            session.commit()

        status_code, body = await request_json(
            app,
            "/api/v1/auth/me",
            headers={"cookie": f"{AUTH_COOKIE_NAME}={token}"},
        )
        self.assertEqual(status_code, 401)
        self.assertEqual(body, {"detail": "Authentication required"})

    async def test_database_failure_fails_closed_with_sanitized_response(self) -> None:
        token = "fictional-session-token"
        with patch(
            "backend.app.modules.auth.service.repository.find_session_with_user",
            side_effect=OperationalError(
                "SELECT auth_session",
                {},
                RuntimeError("private database details"),
            ),
        ):
            status_code, body = await request_json(
                app,
                "/api/v1/auth/me",
                headers={"cookie": f"{AUTH_COOKIE_NAME}={token}"},
            )

        self.assertEqual(status_code, 503)
        self.assertNotIn("private database details", str(body))

    async def test_logout_revokes_session_and_clears_cookie(self) -> None:
        _, _, headers = await self.login()
        raw_token = self.cookie_value(headers["set-cookie"])

        status_code, body, response_headers = await request_response(
            app,
            "/api/v1/auth/logout",
            method="POST",
            headers={"cookie": f"{AUTH_COOKIE_NAME}={raw_token}"},
        )

        self.assertEqual(status_code, 204)
        self.assertEqual(body, {})
        self.assertIn(f"{AUTH_COOKIE_NAME}=", response_headers["set-cookie"])
        self.assertIn("max-age=0", response_headers["set-cookie"].lower())
        with self.session_factory() as session:
            auth_session = session.scalar(select(AuthSession))
            self.assertIsNotNone(auth_session.revoked_at)
            event_types = list(
                session.scalars(
                    select(SecurityEvent.event_type).order_by(SecurityEvent.created_at)
                )
            )
            self.assertEqual(event_types, ["auth.login_succeeded", "auth.logout"])

        status_code, body = await request_json(
            app,
            "/api/v1/auth/me",
            headers={"cookie": f"{AUTH_COOKIE_NAME}={raw_token}"},
        )
        self.assertEqual(status_code, 401)
        self.assertEqual(body, {"detail": "Authentication required"})

    async def test_logout_without_cookie_is_idempotent(self) -> None:
        status_code, body, headers = await request_response(
            app,
            "/api/v1/auth/logout",
            method="POST",
        )
        self.assertEqual(status_code, 204)
        self.assertEqual(body, {})
        self.assertIn(f"{AUTH_COOKIE_NAME}=", headers["set-cookie"])


if __name__ == "__main__":
    unittest.main()

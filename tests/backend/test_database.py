import os
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

from alembic.config import Config
from alembic.script import ScriptDirectory
from pydantic import ValidationError
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.database import (
    dispose_engine,
    get_db_session,
    get_engine,
    get_session_factory,
)
from backend.app.db.base import Base

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
TEST_DATABASE_URL = (
    "postgresql+psycopg://demo_user:demo_password@127.0.0.1/inba_hospital_dev"
)


class SettingsTests(unittest.TestCase):
    def test_valid_database_url_and_timezone(self) -> None:
        settings = Settings(
            _env_file=None,
            database_url=TEST_DATABASE_URL,
            app_timezone="Asia/Kolkata",
        )

        self.assertEqual(settings.app_timezone, "Asia/Kolkata")
        self.assertNotIn("demo_password", repr(settings))

    def test_database_url_requires_psycopg_and_database(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, database_url="sqlite:///test.db")

        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                database_url="postgresql+psycopg://localhost",
            )

    def test_invalid_timezone_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                database_url=TEST_DATABASE_URL,
                app_timezone="Not/A_Real_Zone",
            )

    def test_production_requires_secure_auth_cookie(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                database_url=TEST_DATABASE_URL,
                app_env="production",
                auth_cookie_secure=False,
            )

    def test_database_url_is_required_when_settings_are_loaded(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(_env_file=None)

    def test_settings_load_database_url_from_environment(self) -> None:
        get_settings.cache_clear()
        with patch.dict(os.environ, {"DATABASE_URL": TEST_DATABASE_URL}):
            try:
                self.assertEqual(get_settings().database_url, TEST_DATABASE_URL)
            finally:
                get_settings.cache_clear()


class DatabaseLifecycleTests(unittest.TestCase):
    def tearDown(self) -> None:
        get_session_factory.cache_clear()
        get_engine.cache_clear()
        get_settings.cache_clear()

    def test_engine_is_cached_and_uses_bounded_pool_settings(self) -> None:
        engine = MagicMock(spec=Engine)
        settings = Settings(_env_file=None, database_url=TEST_DATABASE_URL)
        with (
            patch(
                "backend.app.core.database.get_settings",
                return_value=settings,
            ),
            patch(
                "backend.app.core.database.create_engine",
                return_value=engine,
            ) as create_engine,
        ):
            first = get_engine()
            second = get_engine()

        self.assertIs(first, second)
        create_engine.assert_called_once_with(
            TEST_DATABASE_URL,
            pool_size=5,
            max_overflow=5,
            pool_timeout=10,
            pool_recycle=1800,
            pool_pre_ping=True,
        )

    def test_dispose_engine_releases_cached_pool(self) -> None:
        engine = MagicMock(spec=Engine)
        settings = Settings(_env_file=None, database_url=TEST_DATABASE_URL)
        with (
            patch(
                "backend.app.core.database.get_settings",
                return_value=settings,
            ),
            patch(
                "backend.app.core.database.create_engine",
                return_value=engine,
            ),
        ):
            get_engine()
            dispose_engine()

        engine.dispose.assert_called_once_with()
        self.assertEqual(get_engine.cache_info().currsize, 0)

    def test_session_closes_after_successful_dependency_use(self) -> None:
        session = MagicMock(spec=Session)
        with patch(
            "backend.app.core.database.get_session_factory",
            return_value=MagicMock(return_value=session),
        ):
            dependency = get_db_session()
            self.assertIs(next(dependency), session)
            dependency.close()

        session.close.assert_called_once_with()
        session.rollback.assert_not_called()

    def test_session_rolls_back_and_closes_after_error(self) -> None:
        session = MagicMock(spec=Session)
        with patch(
            "backend.app.core.database.get_session_factory",
            return_value=MagicMock(return_value=session),
        ):
            dependency = get_db_session()
            next(dependency)
            with self.assertRaisesRegex(RuntimeError, "test failure"):
                dependency.throw(RuntimeError("test failure"))

        session.rollback.assert_called_once_with()
        session.close.assert_called_once_with()


class AlembicConfigurationTests(unittest.TestCase):
    def test_alembic_discovers_patient_billing_revision_after_auth(self) -> None:
        config_path = REPOSITORY_ROOT / "backend" / "alembic.ini"
        config = Config(str(config_path))
        scripts = ScriptDirectory.from_config(config)

        self.assertEqual(scripts.dir, str(REPOSITORY_ROOT / "backend" / "alembic"))
        self.assertEqual(scripts.get_heads(), ["0003_patients_billing"])
        auth_revision = scripts.get_revision("0002_auth_rbac_foundation")
        self.assertIsNotNone(auth_revision)
        self.assertEqual(auth_revision.down_revision, "0001_phase1_baseline")
        business_revision = scripts.get_revision("0003_patients_billing")
        self.assertIsNotNone(business_revision)
        self.assertEqual(business_revision.down_revision, "0002_auth_rbac_foundation")
        self.assertEqual(
            set(Base.metadata.tables),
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
        )

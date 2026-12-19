from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import unittest
from unittest.mock import patch
from uuid import uuid4

from argon2 import PasswordHasher
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import get_db_session
from backend.app.core.security import hash_password, hash_session_token
from backend.app.db.base import Base
from backend.app.main import app
from backend.app.modules.billing.models import InvoiceStatus, PatientInvoice, Payment
from backend.app.modules.patients.models import Patient
from backend.app.modules.users.models import (
    AuthSession,
    Permission,
    User,
    UserPermission,
    UserRole,
)
from tests.backend.asgi import request_json


class DashboardEndpointTests(unittest.IsolatedAsyncioTestCase):
    password = "fictional-dashboard-password"
    today = date(2026, 12, 19)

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
        self.hasher_patcher = patch(
            "backend.app.core.security.password_hasher",
            PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1),
        )
        self.hasher_patcher.start()

        with self.session_factory() as session:
            self.admin = User(
                username="dashboard-admin",
                password_hash=hash_password(self.password),
                role=UserRole.ADMIN,
                is_active=True,
            )
            self.staff = User(
                username="dashboard-staff",
                password_hash=hash_password(self.password),
                role=UserRole.STAFF,
                is_active=True,
            )
            billing_permission = Permission(
                code="BILLING_VIEW",
                description="View invoices",
                module="billing",
                is_active=True,
            )
            patient_permission = Permission(
                code="PATIENT_VIEW",
                description="View patient records",
                module="patients",
                is_active=True,
            )
            session.add_all(
                [
                    self.admin,
                    self.staff,
                    billing_permission,
                    patient_permission,
                ]
            )
            session.commit()
            self.admin_id = self.admin.id
            self.staff_id = self.staff.id

        app.dependency_overrides[get_db_session] = self.get_database_session

    def tearDown(self) -> None:
        app.dependency_overrides.pop(get_db_session, None)
        self.hasher_patcher.stop()
        from backend.app.core import security

        security._dummy_password_hash.cache_clear()
        self.engine.dispose()

    def get_database_session(self):
        with self.session_factory() as session:
            yield session

    def create_cookie(self, user_id) -> str:
        token = f"fictional-dashboard-session-{uuid4()}"
        now = datetime.now(timezone.utc)
        with self.session_factory() as session:
            session.add(
                AuthSession(
                    user_id=user_id,
                    token_hash=hash_session_token(token),
                    created_at=now,
                    expires_at=now + timedelta(hours=1),
                    last_activity_at=now,
                )
            )
            session.commit()
        return f"inba_session={token}"

    def grant(self, permission_code: str) -> None:
        with self.session_factory() as session:
            permission = session.scalar(
                select(Permission).where(Permission.code == permission_code)
            )
            assert permission is not None
            session.add(
                UserPermission(
                    user_id=self.staff_id,
                    permission_id=permission.id,
                    granted_by=self.admin_id,
                )
            )
            session.commit()

    async def request(self, path: str, *, user_id=None):
        headers = (
            {"cookie": self.create_cookie(user_id)} if user_id is not None else {}
        )
        return await request_json(app, path, headers=headers)

    def add_patient(self, created_at: datetime) -> Patient:
        patient = Patient(
            registration_number=f"TEST-{uuid4().hex[:12]}",
            name="Synthetic Dashboard Patient",
            normalized_name=f"synthetic-{uuid4().hex}",
            age_at_registration=34,
            gender="Female",
            mobile_number=f"+91{str(uuid4().int)[:10]}",
            address="Synthetic test address",
            created_by=self.admin_id,
            created_at=created_at.astimezone(timezone.utc),
        )
        with self.session_factory() as session:
            session.add(patient)
            session.commit()
            session.refresh(patient)
        return patient

    def add_invoice(
        self,
        patient_id,
        *,
        status: str,
        amount: Decimal,
        finalized_at: datetime | None,
    ) -> PatientInvoice:
        invoice = PatientInvoice(
            patient_id=patient_id,
            invoice_date=date(2026, 12, 19),
            status=status,
            subtotal=amount,
            discount=Decimal("0.00"),
            tax_amount=Decimal("0.00"),
            total=amount,
            created_by=self.admin_id,
            created_at=(
                finalized_at.astimezone(timezone.utc)
                if finalized_at is not None
                else datetime(2026, 12, 19, tzinfo=timezone.utc)
            ),
            finalized_at=(
                finalized_at.astimezone(timezone.utc)
                if finalized_at is not None
                else None
            ),
        )
        with self.session_factory() as session:
            session.add(invoice)
            session.commit()
            session.refresh(invoice)
        return invoice

    async def test_trend_endpoints_require_the_matching_staff_permission(self) -> None:
        billing_path = "/api/v1/dashboard/billing-trend"
        patient_path = "/api/v1/dashboard/patient-trend"

        status_code, _ = await self.request(billing_path, user_id=self.staff_id)
        self.assertEqual(status_code, 403)
        status_code, _ = await self.request(patient_path, user_id=self.staff_id)
        self.assertEqual(status_code, 403)

        self.grant("BILLING_VIEW")
        status_code, billing_body = await self.request(
            billing_path,
            user_id=self.staff_id,
        )
        self.assertEqual(status_code, 200)
        self.assertEqual(len(billing_body["days"]), 7)
        status_code, _ = await self.request(patient_path, user_id=self.staff_id)
        self.assertEqual(status_code, 403)

        self.grant("PATIENT_VIEW")
        status_code, patient_body = await self.request(
            patient_path,
            user_id=self.staff_id,
        )
        self.assertEqual(status_code, 200)
        self.assertEqual(len(patient_body["weeks"]), 8)

    async def test_trends_aggregate_real_records_in_india_calendar_buckets(self) -> None:
        ist = timezone(timedelta(hours=5, minutes=30))
        registered_patient = self.add_patient(
            datetime(2026, 12, 14, 9, tzinfo=ist)
        )
        self.add_patient(datetime(2026, 10, 26, 9, tzinfo=ist))
        self.add_patient(datetime(2026, 10, 25, 23, 59, 59, tzinfo=ist))

        invoice = self.add_invoice(
            registered_patient.id,
            status=InvoiceStatus.FINALIZED.value,
            amount=Decimal("125.50"),
            finalized_at=datetime(2026, 12, 14, 10, tzinfo=ist),
        )
        self.add_invoice(
            registered_patient.id,
            status=InvoiceStatus.DRAFT.value,
            amount=Decimal("200.00"),
            finalized_at=None,
        )
        self.add_invoice(
            registered_patient.id,
            status=InvoiceStatus.CANCELLED.value,
            amount=Decimal("300.00"),
            finalized_at=datetime(2026, 12, 14, 11, tzinfo=ist),
        )
        with self.session_factory() as session:
            session.add(
                Payment(
                    receipt_number=f"TEST-{uuid4()}",
                    invoice_id=invoice.id,
                    amount=Decimal("75.25"),
                    method="Cash",
                    idempotency_key=str(uuid4()),
                    collected_by=self.admin_id,
                    collected_at=datetime(2026, 12, 14, 12, tzinfo=ist).astimezone(
                        timezone.utc
                    ),
                )
            )
            session.commit()

        with patch(
            "backend.app.modules.dashboard.service._india_today",
            return_value=self.today,
        ):
            status_code, billing_body = await self.request(
                "/api/v1/dashboard/billing-trend",
                user_id=self.admin_id,
            )
            status_code_patients, patient_body = await self.request(
                "/api/v1/dashboard/patient-trend",
                user_id=self.admin_id,
            )

        self.assertEqual(status_code, 200)
        self.assertEqual(status_code_patients, 200)
        self.assertEqual(len(billing_body["days"]), 7)
        day = next(
            point for point in billing_body["days"] if point["day"] == "2026-12-14"
        )
        self.assertEqual(day["invoiced_total"], "125.50")
        self.assertEqual(day["collected_total"], "75.25")
        self.assertTrue(
            all(
                point["invoiced_total"] == "0.00"
                for point in billing_body["days"]
                if point["day"] != "2026-12-14"
            )
        )

        self.assertEqual(len(patient_body["weeks"]), 8)
        first_week = patient_body["weeks"][0]
        self.assertEqual(first_week, {"week_start": "2026-10-26", "registrations": 1})
        current_week = next(
            point
            for point in patient_body["weeks"]
            if point["week_start"] == "2026-12-14"
        )
        self.assertEqual(current_week["registrations"], 1)

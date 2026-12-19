import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from argon2 import PasswordHasher
from sqlalchemy import create_engine, event, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from unittest.mock import patch

from backend.app.core.database import get_db_session
from backend.app.core.security import hash_password, hash_session_token
from backend.app.db.base import Base
from backend.app.main import app
from backend.app.modules.billing import repository as billing_repository
from backend.app.modules.billing.models import (
    InvoiceSequence,
    PatientInvoice,
    Payment,
)
from backend.app.modules.users.models import (
    AuthSession,
    Permission,
    SecurityEvent,
    User,
    UserPermission,
    UserRole,
)
from tests.backend.asgi import request_json


class PatientAndBillingEndpointTests(unittest.IsolatedAsyncioTestCase):
    password = "fictional-patient-billing-password"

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
                username="fictional-admin",
                password_hash=hash_password(self.password),
                role=UserRole.ADMIN,
                is_active=True,
            )
            self.staff = User(
                username="fictional-staff",
                password_hash=hash_password(self.password),
                role=UserRole.STAFF,
                is_active=True,
            )
            session.add_all([self.admin, self.staff])
            session.flush()
            for code in (
                "PATIENT_VIEW",
                "PATIENT_CREATE",
                "PATIENT_UPDATE",
                "BILLING_VIEW",
                "BILLING_CREATE",
                "BILLING_UPDATE",
                "PAYMENT_COLLECT",
            ):
                session.add(
                    Permission(
                        code=code,
                        description=code,
                        module=code.split("_", 1)[0],
                        is_active=True,
                    )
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
        token = f"fictional-session-{uuid4()}"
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

    def grant(self, user_id, code: str) -> None:
        with self.session_factory() as session:
            permission = session.scalar(
                select(Permission).where(Permission.code == code)
            )
            assert permission is not None
            session.add(
                UserPermission(
                    user_id=user_id,
                    permission_id=permission.id,
                    granted_by=self.admin_id,
                )
            )
            session.commit()

    async def request(
        self,
        path: str,
        *,
        method: str = "GET",
        user_id=None,
        body: dict[str, object] | None = None,
    ):
        headers = (
            {"cookie": self.create_cookie(user_id)} if user_id is not None else {}
        )
        return await request_json(
            app, path, method=method, headers=headers, body=body
        )

    async def register_patient(self, name: str = "Fictional Test Patient") -> dict:
        status_code, body = await self.request(
            "/api/v1/patients",
            method="POST",
            user_id=self.admin_id,
            body={
                "name": name,
                "age": 34,
                "gender": "Female",
                "mobile_number": "+91 90000 00001",
                "address": "Fictional test address",
                "emergency_contact": None,
            },
        )
        self.assertEqual(status_code, 201, body)
        return body

    async def create_finalized_invoice(
        self, *, patient_id: str, amount: str = "22.35"
    ) -> dict:
        # These are fictional test transactions; all totals are recalculated by the API.
        item = {
            "description": "Test consultation",
            "category": "Consultation",
            "quantity": 1,
            "unit_price": amount,
        }
        status_code, draft = await self.request(
            "/api/v1/billing/invoices",
            method="POST",
            user_id=self.admin_id,
            body={
                "patient_id": patient_id,
                "items": [item],
                "discount": "0.00",
            },
        )
        self.assertEqual(status_code, 201, draft)
        status_code, invoice = await self.request(
            f"/api/v1/billing/invoices/{draft['id']}/finalize",
            method="POST",
            user_id=self.admin_id,
        )
        self.assertEqual(status_code, 200, invoice)
        return invoice

    async def test_admin_permission_catalog_endpoint_returns_orm_records(self) -> None:
        status_code, body = await self.request(
            "/api/v1/admin/permissions", user_id=self.admin_id
        )
        self.assertEqual(status_code, 200, body)
        self.assertIn("PATIENT_VIEW", {item["code"] for item in body})

    async def test_patient_endpoints_enforce_permissions_and_detect_duplicates(self) -> None:
        status_code, _ = await self.request("/api/v1/patients")
        self.assertEqual(status_code, 401)

        status_code, _ = await self.request(
            "/api/v1/patients",
            method="POST",
            user_id=self.staff_id,
            body={
                "name": "Fictional Test Patient",
                "age": 34,
                "gender": "Female",
                "mobile_number": "+91 90000 00001",
                "address": "Fictional test address",
            },
        )
        self.assertEqual(status_code, 403)

        self.grant(self.staff_id, "PATIENT_CREATE")
        self.grant(self.staff_id, "PATIENT_VIEW")
        patient = await self.register_patient()
        self.assertTrue(patient["registration_number"].startswith("INBA-"))
        self.assertNotIn("password_hash", patient)

        status_code, duplicate = await self.request(
            "/api/v1/patients",
            method="POST",
            user_id=self.admin_id,
            body={
                "name": "fictional test patient",
                "age": 34,
                "gender": "Female",
                "mobile_number": "+91 90000 00001",
                "address": "Another fictional address",
            },
        )
        self.assertEqual(status_code, 409, duplicate)

        status_code, page = await self.request(
            f"/api/v1/patients?query={patient['registration_number']}",
            user_id=self.staff_id,
        )
        self.assertEqual(status_code, 200, page)
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["id"], patient["id"])

    async def test_draft_finalization_decimal_totals_and_invoice_numbering(self) -> None:
        patient = await self.register_patient()
        draft_status, draft = await self.request(
            "/api/v1/billing/invoices",
            method="POST",
            user_id=self.admin_id,
            body={
                "patient_id": patient["id"],
                "items": [
                    {
                        "description": "Consultation",
                        "category": "Consultation",
                        "quantity": 2,
                        "unit_price": "12.35",
                    }
                ],
                "discount": "2.35",
            },
        )
        self.assertEqual(draft_status, 201, draft)
        self.assertEqual(Decimal(str(draft["subtotal"])), Decimal("24.70"))
        self.assertEqual(Decimal(str(draft["total"])), Decimal("22.35"))
        self.assertIsNone(draft["invoice_number"])

        status_code, invoice = await self.request(
            f"/api/v1/billing/invoices/{draft['id']}/finalize",
            method="POST",
            user_id=self.admin_id,
        )
        self.assertEqual(status_code, 200, invoice)
        self.assertRegex(invoice["invoice_number"], r"^INB/\d{4}-\d{2}/\d{6}$")
        self.assertEqual(invoice["payment_status"], "UNPAID")

        second = await self.create_finalized_invoice(patient_id=patient["id"])
        self.assertTrue(second["invoice_number"].endswith("/000002"))

        status_code, changed = await self.request(
            f"/api/v1/billing/invoices/{invoice['id']}",
            method="PATCH",
            user_id=self.admin_id,
            body={
                "patient_id": patient["id"],
                "items": [
                    {
                        "description": "Changed",
                        "category": "Consultation",
                        "quantity": 1,
                        "unit_price": "1.00",
                    }
                ],
                "discount": "0.00",
            },
        )
        self.assertEqual(status_code, 409, changed)

    async def test_payments_are_idempotent_partial_and_cannot_overcollect(self) -> None:
        patient = await self.register_patient()
        invoice = await self.create_finalized_invoice(patient_id=patient["id"])
        invoice_id = invoice["id"]
        request = {
            "amount": "10.00",
            "method": "Cash",
            "reference_number": None,
            "idempotency_key": str(uuid4()),
        }
        status_code, first = await self.request(
            f"/api/v1/billing/invoices/{invoice_id}/payments",
            method="POST",
            user_id=self.admin_id,
            body=request,
        )
        self.assertEqual(status_code, 200, first)
        self.assertEqual(first["invoice"]["payment_status"], "PARTIALLY_PAID")
        self.assertEqual(
            Decimal(str(first["invoice"]["outstanding_balance"])),
            Decimal("12.35"),
        )
        receipt_number = first["receipt"]["payment"]["receipt_number"]

        status_code, replay = await self.request(
            f"/api/v1/billing/invoices/{invoice_id}/payments",
            method="POST",
            user_id=self.admin_id,
            body=request,
        )
        self.assertEqual(status_code, 200, replay)
        self.assertEqual(
            replay["receipt"]["payment"]["receipt_number"], receipt_number
        )

        conflicting_retry = {**request, "amount": "11.00"}
        status_code, _ = await self.request(
            f"/api/v1/billing/invoices/{invoice_id}/payments",
            method="POST",
            user_id=self.admin_id,
            body=conflicting_retry,
        )
        self.assertEqual(status_code, 409)

        status_code, _ = await self.request(
            f"/api/v1/billing/invoices/{invoice_id}/payments",
            method="POST",
            user_id=self.admin_id,
            body={
                "amount": "20.00",
                "method": "UPI",
                "idempotency_key": str(uuid4()),
            },
        )
        self.assertEqual(status_code, 409)

        status_code, final = await self.request(
            f"/api/v1/billing/invoices/{invoice_id}/payments",
            method="POST",
            user_id=self.admin_id,
            body={
                "amount": "12.35",
                "method": "Card",
                "idempotency_key": str(uuid4()),
            },
        )
        self.assertEqual(status_code, 200, final)
        self.assertEqual(final["invoice"]["payment_status"], "PAID")
        self.assertEqual(
            Decimal(str(final["invoice"]["outstanding_balance"])),
            Decimal("0.00"),
        )

        status_code, receipt = await self.request(
            f"/api/v1/billing/receipts/{receipt_number}", user_id=self.admin_id
        )
        self.assertEqual(status_code, 200, receipt)
        self.assertEqual(receipt["payment"]["id"], first["receipt"]["payment"]["id"])

    async def test_admin_credit_refund_and_cancel_are_explicit_and_audited(self) -> None:
        patient = await self.register_patient()
        invoice = await self.create_finalized_invoice(
            patient_id=patient["id"], amount="100.00"
        )
        status_code, collected = await self.request(
            f"/api/v1/billing/invoices/{invoice['id']}/payments",
            method="POST",
            user_id=self.admin_id,
            body={
                "amount": "60.00",
                "method": "UPI",
                "idempotency_key": str(uuid4()),
            },
        )
        self.assertEqual(status_code, 200, collected)

        status_code, credited = await self.request(
            f"/api/v1/billing/invoices/{invoice['id']}/credit-notes",
            method="POST",
            user_id=self.admin_id,
            body={
                "amount": "20.00",
                "reason": "Fictional billing correction",
                "idempotency_key": str(uuid4()),
            },
        )
        self.assertEqual(status_code, 200, credited)
        self.assertEqual(
            Decimal(str(credited["outstanding_balance"])), Decimal("20.00")
        )

        payment_id = collected["receipt"]["payment"]["id"]
        status_code, _ = await self.request(
            f"/api/v1/billing/payments/{payment_id}/refunds",
            method="POST",
            user_id=self.admin_id,
            body={
                "amount": "10.00",
                "reason": "Fictional externally processed refund",
                "idempotency_key": str(uuid4()),
            },
        )
        self.assertEqual(status_code, 422)

        status_code, refunded = await self.request(
            f"/api/v1/billing/payments/{payment_id}/refunds",
            method="POST",
            user_id=self.admin_id,
            body={
                "amount": "10.00",
                "reason": "Fictional externally processed refund",
                "idempotency_key": str(uuid4()),
                "external_refund_confirmed": True,
            },
        )
        self.assertEqual(status_code, 200, refunded)
        self.assertEqual(
            Decimal(str(refunded["remaining_balance"])), Decimal("30.00")
        )

        status_code, _ = await self.request(
            f"/api/v1/billing/invoices/{invoice['id']}/cancel",
            method="POST",
            user_id=self.admin_id,
            body={"reason": "Attempt cancellation with records"},
        )
        self.assertEqual(status_code, 409)

        unpaid_invoice = await self.create_finalized_invoice(
            patient_id=patient["id"], amount="9.00"
        )
        status_code, cancelled = await self.request(
            f"/api/v1/billing/invoices/{unpaid_invoice['id']}/cancel",
            method="POST",
            user_id=self.admin_id,
            body={"reason": "Fictional duplicate invoice"},
        )
        self.assertEqual(status_code, 200, cancelled)
        self.assertEqual(cancelled["status"], "CANCELLED")

        with self.session_factory() as session:
            events = list(
                session.scalars(
                    select(SecurityEvent)
                )
            )
            event_types = {event.event_type for event in events}
            self.assertIn("billing.payment_collected", event_types)
            self.assertIn("billing.credit_note_issued", event_types)
            self.assertIn("billing.refund_recorded", event_types)
            for event in events:
                self.assertNotIn("password", str(event.event_metadata).lower())
                self.assertNotIn("token", str(event.event_metadata).lower())

    async def test_staff_requires_specific_patient_and_billing_permissions(self) -> None:
        patient = await self.register_patient()
        status_code, _ = await self.request(
            "/api/v1/billing/invoices",
            method="POST",
            user_id=self.staff_id,
            body={
                "patient_id": patient["id"],
                "items": [
                    {
                        "description": "Consultation",
                        "category": "Consultation",
                        "quantity": 1,
                        "unit_price": "10.00",
                    }
                ],
            },
        )
        self.assertEqual(status_code, 403)

        self.grant(self.staff_id, "BILLING_CREATE")
        status_code, draft = await self.request(
            "/api/v1/billing/invoices",
            method="POST",
            user_id=self.staff_id,
            body={
                "patient_id": patient["id"],
                "items": [
                    {
                        "description": "Consultation",
                        "category": "Consultation",
                        "quantity": 1,
                        "unit_price": "10.00",
                    }
                ],
            },
        )
        self.assertEqual(status_code, 201, draft)

        status_code, _ = await self.request(
            f"/api/v1/billing/invoices/{draft['id']}/finalize",
            method="POST",
            user_id=self.staff_id,
        )
        self.assertEqual(status_code, 200)

        status_code, _ = await self.request(
            f"/api/v1/billing/invoices/{draft['id']}/payments",
            method="POST",
            user_id=self.staff_id,
            body={
                "amount": "1.00",
                "method": "Cash",
                "idempotency_key": str(uuid4()),
            },
        )
        self.assertEqual(status_code, 403)

    def test_invoice_row_lock_is_compiled_for_postgresql(self) -> None:
        class CaptureSession:
            statement = None

            def scalar(self, statement):
                self.statement = statement
                return None

        session = CaptureSession()
        billing_repository.get_invoice(session, uuid4(), lock=True)
        compiled = str(session.statement.compile(dialect=postgresql.dialect()))
        self.assertIn("FOR UPDATE", compiled)

    def test_invoice_sequences_and_payment_amounts_use_decimal_database_types(self) -> None:
        self.assertEqual(InvoiceSequence.__table__.c.last_number.type.python_type, int)
        self.assertIs(
            PatientInvoice.__table__.c.total.type.python_type,
            Decimal,
        )
        self.assertIs(Payment.__table__.c.amount.type.python_type, Decimal)

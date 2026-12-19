import json
import unittest
from unittest.mock import MagicMock, patch

from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from backend.app.core.config import Settings
from backend.app.core.database import get_engine
from backend.app.main import app
from tests.backend.asgi import request_json


class HealthEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_health_endpoint_returns_service_status(self) -> None:
        messages: list[dict[str, object]] = []
        request_sent = False

        async def receive() -> dict[str, object]:
            nonlocal request_sent
            if request_sent:
                return {"type": "http.disconnect"}
            request_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: dict[str, object]) -> None:
            messages.append(message)

        await app(
            {
                "type": "http",
                "asgi": {"version": "3.0", "spec_version": "2.3"},
                "http_version": "1.1",
                "method": "GET",
                "scheme": "http",
                "path": "/health",
                "raw_path": b"/health",
                "query_string": b"",
                "root_path": "",
                "headers": [],
                "client": ("testclient", 50000),
                "server": ("testserver", 80),
            },
            receive,
            send,
        )

        response_start = next(
            message for message in messages if message["type"] == "http.response.start"
        )
        response_body = next(
            message for message in messages if message["type"] == "http.response.body"
        )

        self.assertEqual(response_start["status"], 200)
        self.assertEqual(
            json.loads(response_body["body"]),
            {
                "status": "healthy",
                "application": "INBA Hospital API",
                "version": "1.0.0",
            },
        )

    async def test_database_health_reports_success(self) -> None:
        engine = MagicMock()
        connection = engine.connect.return_value.__enter__.return_value

        with patch("backend.app.api.health.get_engine", return_value=engine):
            status, body = await request_json(app, "/health/db")

        self.assertEqual(status, 200)
        self.assertEqual(
            body,
            {"status": "healthy", "database": "available"},
        )
        connection.execute.assert_called_once()

    async def test_database_health_sanitizes_connection_failure(self) -> None:
        engine = MagicMock()
        engine.connect.side_effect = OperationalError(
            "SELECT 1",
            {},
            RuntimeError("private connection detail"),
        )

        with patch("backend.app.api.health.get_engine", return_value=engine):
            status, body = await request_json(app, "/health/db")

        self.assertEqual(status, 503)
        self.assertEqual(
            body,
            {
                "detail": {
                    "status": "unavailable",
                    "database": "unavailable",
                }
            },
        )
        self.assertNotIn("private connection detail", json.dumps(body))

    async def test_database_health_sanitizes_invalid_configuration(self) -> None:
        get_engine.cache_clear()
        with self.assertRaises(ValidationError) as validation_error:
            Settings(_env_file=None)

        with patch(
            "backend.app.core.database.get_settings",
            side_effect=validation_error.exception,
        ):
            status, body = await request_json(app, "/health/db")

        get_engine.cache_clear()
        self.assertEqual(status, 503)
        self.assertEqual(
            body,
            {
                "detail": {
                    "status": "unavailable",
                    "database": "unavailable",
                }
            },
        )
        self.assertNotIn("database_url", json.dumps(body))

    async def test_liveness_remains_healthy_without_database_settings(self) -> None:
        with patch("backend.app.core.database.get_settings", side_effect=AssertionError):
            status, body = await request_json(app, "/health")

        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "healthy")


if __name__ == "__main__":
    unittest.main()

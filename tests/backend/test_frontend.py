import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI
from starlette.types import Message

from backend.app.web import mount_frontend


async def request_body(app: FastAPI, path: str) -> tuple[int, bytes, dict[str, str]]:
    messages: list[Message] = []
    request_sent = False

    async def receive() -> Message:
        nonlocal request_sent
        if request_sent:
            return {"type": "http.disconnect"}
        request_sent = True
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        messages.append(message)

    await app(
        {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": b"",
            "root_path": "",
            "headers": [],
            "client": ("testclient", 50000),
            "server": ("testserver", 80),
        },
        receive,
        send,
    )
    start = next(message for message in messages if message["type"] == "http.response.start")
    body = b"".join(
        message.get("body", b"")
        for message in messages
        if message["type"] == "http.response.body"
    )
    headers = {
        name.decode("latin-1").lower(): value.decode("latin-1")
        for name, value in start["headers"]
    }
    return int(start["status"]), body, headers


class FrontendServingTests(unittest.IsolatedAsyncioTestCase):
    async def test_serves_index_spa_routes_and_assets(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            dist_dir = Path(temporary_directory)
            assets_dir = dist_dir / "assets"
            assets_dir.mkdir()
            (dist_dir / "index.html").write_text("<html>app</html>", encoding="utf-8")
            (assets_dir / "app.js").write_text("bundle", encoding="utf-8")
            app = FastAPI()
            mount_frontend(app, dist_dir)

            for path in ("/", "/login", "/patients", "/billing", "/staff"):
                with self.subTest(path=path):
                    status, body, headers = await request_body(app, path)
                    self.assertEqual(status, 200)
                    self.assertEqual(body, b"<html>app</html>")
                    self.assertEqual(headers["cache-control"], "no-cache")

            status, body, headers = await request_body(app, "/assets/app.js")
            self.assertEqual(status, 200)
            self.assertEqual(body, b"bundle")

    async def test_unknown_api_and_spa_paths_remain_not_found(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            dist_dir = Path(temporary_directory)
            (dist_dir / "assets").mkdir()
            (dist_dir / "index.html").write_text("<html>app</html>", encoding="utf-8")
            app = FastAPI()
            mount_frontend(app, dist_dir)

            for path in ("/api/v1/not-found", "/unknown", "/assets/../../secret"):
                with self.subTest(path=path):
                    status, _, _ = await request_body(app, path)
                    self.assertEqual(status, 404)

    async def test_missing_build_does_not_add_spa_fallback(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            app = FastAPI()
            mount_frontend(app, Path(temporary_directory))

            status, _, _ = await request_body(app, "/billing")
            self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

SPA_ROUTES = frozenset({"/login", "/patients", "/billing", "/staff"})


def mount_frontend(app: FastAPI, dist_dir: Path) -> None:
    index_file = dist_dir / "index.html"
    assets_dir = dist_dir / "assets"
    if not index_file.is_file():
        return
    if not assets_dir.is_dir():
        raise RuntimeError("The frontend build is missing its assets directory.")

    app.mount(
        "/assets",
        StaticFiles(directory=assets_dir),
        name="frontend-assets",
    )

    def serve_index() -> FileResponse:
        return FileResponse(
            index_file,
            headers={"Cache-Control": "no-cache"},
        )

    app.add_api_route("/", serve_index, methods=["GET"], include_in_schema=False)

    def serve_spa_route(path: str) -> FileResponse:
        if f"/{path}" not in SPA_ROUTES:
            raise HTTPException(status_code=404, detail="Not found")
        return serve_index()

    app.add_api_route(
        "/{path:path}",
        serve_spa_route,
        methods=["GET"],
        include_in_schema=False,
    )

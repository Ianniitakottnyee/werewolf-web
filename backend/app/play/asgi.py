"""Server mandiri mode bermain: API + file frontend hasil build.

    uvicorn app.play.asgi:app --host 0.0.0.0 --port 8000

Frontend dicari di `frontend/dist` (lihat frontend/README.md untuk cara build). Jika belum ada, hanya API yang tersedia.
Untuk memasang ke FastAPI yang sudah ada, cukup:  `app.mount("/api/play", play_app)` (lihat app/main.py).
"""
from __future__ import annotations

import os
from pathlib import Path

from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route

from .api import play_app

DIST = Path(os.environ.get("WEREWOLF_DIST") or Path(__file__).resolve().parents[3] / "frontend" / "dist")


async def spa(request) -> Response:
    """Sajikan file statis; selain itu index.html (rute frontend memakai hash, jadi cukup satu halaman)."""
    rel = request.path_params.get("path", "")
    target = (DIST / rel).resolve()
    if rel and DIST.resolve() in target.parents and target.is_file():
        return FileResponse(target, headers={"Cache-Control": "no-cache" if target.suffix == ".html" else "public, max-age=3600"})
    index = DIST / "index.html"
    if index.is_file():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return JSONResponse({"detail": "Frontend belum dibangun. Jalankan build di folder frontend/."}, status_code=404)


app = Starlette(routes=[
    Mount("/api/play", app=play_app),
    Route("/{path:path}", spa),
])

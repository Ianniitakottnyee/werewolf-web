"""API HTTP mode bermain (Starlette). Dipasang di FastAPI lewat `app.mount("/api/play", play_app)` atau dijalankan
sendiri lewat `app/play/asgi.py`.

Semua state ada di memori proses (satu proses = satu server permainan). Seluruh aturan dihitung di server; klien
hanya mengirim `act` dan menerima `RoomView` per pemain (lihat views.py dan frontend/src/types.ts).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import time
import traceback

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from . import catalog, views
from .room import AVATARS, Room, RoomError
from .store import Store, clean_client, default_store

log = logging.getLogger("werewolf.play")
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MAX_ROOMS = 300
IDLE_LOBBY_SECONDS = 30 * 60
IDLE_ENDED_SECONDS = 20 * 60
IDLE_PLAYING_SECONDS = 45 * 60
MAX_WAIT = 25.0


class Manager:
    def __init__(self, clock=time.time, store: Store | None = None):
        self.clock = clock
        self.rooms: dict[str, Room] = {}
        self.task: asyncio.Task | None = None
        self.errors: dict[str, int] = {}
        self._store = store

    @property
    def store(self) -> Store:
        """Database riwayat. Bila tidak diberikan, dibuat saat pertama dipakai dari variabel lingkungan WEREWOLF_DB."""
        return self._store if self._store is not None else default_store()

    def record(self, room: Room) -> None:
        """Dipanggil Room saat permainan selesai: simpan hasil + lini masa ke riwayat untuk pemain manusia yang punya id perangkat."""
        snap = room.result_snapshot
        clients = {i: s.client for i, s in enumerate(room.seats, 1) if s.kind == "human" and s.client}
        if snap is None or not clients:
            return
        now = time.time()
        started = now - max(0.0, self.clock() - room.started_at) if room.started_at is not None else None
        self.store.save(snap, clients, room.code, started_at=started, finished_at=now)

    def create(self) -> Room:
        if len(self.rooms) >= MAX_ROOMS:
            self.cleanup(force=True)
            if len(self.rooms) >= MAX_ROOMS:
                raise RoomError("Server sedang penuh. Coba lagi sebentar.", 503)
        for _ in range(50):
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(5))
            if code not in self.rooms:
                room = Room(code, clock=self.clock)
                room.on_finish = self.record
                self.rooms[code] = room
                return room
        raise RoomError("Gagal membuat kode ruang.", 500)

    def get(self, code: str) -> Room:
        room = self.rooms.get((code or "").strip().upper())
        if room is None:
            raise RoomError("Ruang tidak ditemukan. Periksa kode atau tautan undangan.", 404)
        return room

    def cleanup(self, force: bool = False) -> None:
        now = self.clock()
        for code, room in list(self.rooms.items()):
            idle = now - room.touched
            limit = {"lobby": IDLE_LOBBY_SECONDS, "finished": IDLE_ENDED_SECONDS}.get(room.status, IDLE_PLAYING_SECONDS)
            if idle > limit or (force and idle > 120 and not room.humans()):
                del self.rooms[code]
                self.errors.pop(code, None)

    def tick_all(self) -> None:
        for code, room in list(self.rooms.items()):
            try:
                room.tick()
                sig = tuple(s["connected"] for s in views.slots_view(room))
                old = getattr(room, "_sig", None)
                if sig != old:
                    room._sig = sig
                    if old is not None:          # pengamatan pertama hanya mencatat; perubahan sebelumnya sudah membump versi sendiri
                        room.bump()
                self.errors[code] = 0
            except Exception:  # satu ruang rusak tidak boleh mematikan server
                self.errors[code] = self.errors.get(code, 0) + 1
                log.error("tick error di ruang %s:\n%s", code, traceback.format_exc())
                if self.errors[code] >= 5 and room.status == "playing":
                    try:
                        room.abort("Terjadi kesalahan di server. Permainan dihentikan.")
                    except Exception:
                        room.status = "finished"
                    self.errors[code] = 0

    async def run(self) -> None:
        n = 0
        while True:
            await asyncio.sleep(0.3)
            self.tick_all()
            n += 1
            if n % 200 == 0:
                self.cleanup()

    def ensure_ticker(self) -> None:
        if self.task is None or self.task.done():
            self.task = asyncio.get_running_loop().create_task(self.run())


# Opsional untuk pengujian: WEREWOLF_TIME_SCALE=6 membuat semua timer permainan berjalan 6x lebih cepat.
_SCALE = float(os.environ.get("WEREWOLF_TIME_SCALE") or 1)
_T0 = time.time()


def _clock() -> float:
    return _T0 + (time.time() - _T0) * _SCALE


MGR = Manager(clock=_clock if _SCALE != 1 else time.time)


# ------------------------------------------------------------------ helper HTTP
def ok(data: dict, status: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})


def fail(msg: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"ok": False, "error": msg}, status_code=status, headers={"Cache-Control": "no-store"})


async def body_of(request: Request) -> dict:
    try:
        data = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        raise RoomError("Isi permintaan bukan JSON yang valid.")
    if not isinstance(data, dict):
        raise RoomError("Isi permintaan harus berupa objek JSON.")
    return data


def guarded(fn):
    async def wrapper(request: Request):
        MGR.ensure_ticker()
        try:
            return await fn(request)
        except RoomError as e:
            return fail(str(e), e.status)
    return wrapper


# ------------------------------------------------------------------ endpoint
@guarded
async def health(request: Request):
    return ok({"status": "ok", "service": "werewolf-play", "rooms": len(MGR.rooms)})


@guarded
async def get_meta(request: Request):
    return JSONResponse(catalog.meta(), headers={"Cache-Control": "public, max-age=300"})


@guarded
async def get_lore(request: Request):
    return JSONResponse(catalog.lore(), headers={"Cache-Control": "public, max-age=300"})


@guarded
async def history_list(request: Request):
    """Riwayat pertandingan milik id perangkat (`?client=`). Tanpa id yang sah, daftar kosong."""
    client = request.query_params.get("client")
    try:
        limit = int(request.query_params.get("limit") or 50)
    except ValueError:
        raise RoomError("Parameter tidak valid.")
    return ok({"matches": MGR.store.list_for(client, limit)})


@guarded
async def history_detail(request: Request):
    """Rincian satu pertandingan (hasil, semua role, lini masa lengkap). Hanya untuk perangkat yang ikut bermain di dalamnya."""
    try:
        match_id = int(request.path_params["match_id"])
    except ValueError:
        raise RoomError("Pertandingan tidak ditemukan.", 404)
    snap = MGR.store.get(match_id, request.query_params.get("client"))
    if snap is None:
        raise RoomError("Pertandingan tidak ditemukan.", 404)
    return ok(snap)


@guarded
async def create_room(request: Request):
    data = await body_of(request)
    room = MGR.create()
    seat, token = room.join(str(data.get("name", "")), data.get("avatar"), client=clean_client(data.get("client")))
    return ok({"code": room.code, "token": token, "seat": seat}, 201)


@guarded
async def join_room(request: Request):
    data = await body_of(request)
    room = MGR.get(request.path_params["code"])
    token = data.get("token") if isinstance(data.get("token"), str) else None
    seat, tok = room.join(str(data.get("name", "")), data.get("avatar"), token, client=clean_client(data.get("client")))
    return ok({"code": room.code, "token": tok, "seat": seat})


@guarded
async def get_room(request: Request):
    room = MGR.get(request.path_params["code"])
    token = request.query_params.get("token") or None
    try:
        since = int(request.query_params.get("since") or 0)
        wait = max(0.0, min(float(request.query_params.get("wait") or 0), MAX_WAIT))
    except ValueError:
        raise RoomError("Parameter tidak valid.")
    seat = room.seat_of(token)
    room.touch(seat)
    end = time.monotonic() + wait
    while since and room.version == since and time.monotonic() < end:
        await asyncio.sleep(0.2)
        room.touch(seat)
        if await request.is_disconnected():
            break
    if since and room.version == since:
        return ok({"unchanged": True, "version": room.version})
    return ok(views.room_view(room, token))


@guarded
async def act(request: Request):
    data = await body_of(request)
    room = MGR.get(request.path_params["code"])
    token = data.get("token") if isinstance(data.get("token"), str) else None
    room.act(token, data)
    return ok({"ok": True, "view": views.room_view(room, token)})


routes = [
    Route("/health", health),
    Route("/meta", get_meta),
    Route("/lore", get_lore),
    Route("/history", history_list),
    Route("/history/{match_id}", history_detail),
    Route("/rooms", create_room, methods=["POST"]),
    Route("/rooms/{code}/join", join_room, methods=["POST"]),
    Route("/rooms/{code}/act", act, methods=["POST"]),
    Route("/rooms/{code}", get_room, methods=["GET"]),
]

play_app = Starlette(
    routes=routes,
    middleware=[Middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["*"])],
)

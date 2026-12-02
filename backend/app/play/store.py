"""Riwayat pertandingan (SQLite dari pustaka standar, tanpa dependensi tambahan).

Tidak ada akun: pemain dikenali lewat `client` = id acak yang disimpan peramban (localStorage) dan dikirim saat membuat/gabung ruang.
Hanya pemain manusia yang ikut sebuah pertandingan (id perangkat yang sama) yang bisa membuka rincian pertandingan itu.
Yang disimpan hanya hasil akhir (semua role sudah terbuka di layar hasil) beserta lini masa lengkap; token sesi TIDAK pernah disimpan.

Lokasi berkas: variabel lingkungan `WEREWOLF_DB` (bawaan `backend/data/werewolf.db`); `:memory:` didukung untuk pengujian.
"""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
from pathlib import Path

log = logging.getLogger("werewolf.play.store")

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "werewolf.db"
KEEP_MATCHES = 2000          # pertandingan terlama dihapus bila melebihi batas ini
LIST_LIMIT = 50
CLIENT_MAX = 64

SCHEMA = """
CREATE TABLE IF NOT EXISTS matches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT    NOT NULL,
    game_no     INTEGER NOT NULL,
    started_at  REAL,
    finished_at REAL    NOT NULL,
    headline    TEXT    NOT NULL,
    winner_key  TEXT    NOT NULL,
    days        INTEGER NOT NULL,
    payload     TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS participants (
    match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    client   TEXT    NOT NULL,
    seat     INTEGER NOT NULL,
    name     TEXT    NOT NULL,
    role     TEXT    NOT NULL,
    won      INTEGER NOT NULL,
    PRIMARY KEY (match_id, client)
);
CREATE INDEX IF NOT EXISTS ix_participants_client ON participants (client, match_id DESC);
"""


def clean_client(value) -> str | None:
    """Id perangkat yang sah: string 8-64 karakter huruf/angka/-/_ (selain itu diabaikan)."""
    if not isinstance(value, str):
        return None
    v = value.strip()
    if 8 <= len(v) <= CLIENT_MAX and all(c.isascii() and (c.isalnum() or c in "-_") for c in v):
        return v
    return None


class Store:
    def __init__(self, path: str | os.PathLike | None = None, keep: int = KEEP_MATCHES):
        self.path = str(path) if path is not None else str(os.environ.get("WEREWOLF_DB") or DEFAULT_PATH)
        self.keep = keep
        self._lock = threading.RLock()
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA foreign_keys=ON")
            if self.path != ":memory:":
                self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(SCHEMA)
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    # ------------------------------------------------------------------ tulis
    def save(self, snapshot: dict, clients: dict[int, str], code: str, started_at: float | None = None,
             finished_at: float | None = None) -> int:
        """Simpan satu pertandingan selesai. `clients` = {kursi: id perangkat} untuk pemain manusia. Mengembalikan id pertandingan."""
        body = {k: v for k, v in snapshot.items() if k != "token_seats"}          # token sesi tidak boleh masuk database
        winners = set(snapshot.get("winning_seats") or [])
        by_seat = {p["seat"]: p for p in snapshot["players"]}
        with self._lock, self._db:
            cur = self._db.execute(
                "INSERT INTO matches (code, game_no, started_at, finished_at, headline, winner_key, days, payload) VALUES (?,?,?,?,?,?,?,?)",
                (code, int(snapshot.get("game_no") or 0), started_at, finished_at if finished_at is not None else time.time(),
                 snapshot["headline"], snapshot["winner_key"], int(snapshot.get("days") or 0), json.dumps(body, ensure_ascii=False)))
            mid = int(cur.lastrowid)
            for seat, client in clients.items():
                c, p = clean_client(client), by_seat.get(seat)
                if c and p:
                    self._db.execute("INSERT OR REPLACE INTO participants (match_id, client, seat, name, role, won) VALUES (?,?,?,?,?,?)",
                                     (mid, c, seat, p["name"], p["role"], int(seat in winners)))
            self._prune()
        return mid

    def _prune(self) -> None:
        self._db.execute("DELETE FROM matches WHERE id NOT IN (SELECT id FROM matches ORDER BY id DESC LIMIT ?)", (self.keep,))

    # ------------------------------------------------------------------ baca
    def list_for(self, client: str | None, limit: int = LIST_LIMIT) -> list[dict]:
        c = clean_client(client)
        if not c:
            return []
        limit = max(1, min(int(limit), 200))
        with self._lock:
            rows = self._db.execute(
                "SELECT m.id, m.code, m.game_no, m.started_at, m.finished_at, m.headline, m.winner_key, m.days, "
                "p.seat, p.name, p.role, p.won FROM participants p JOIN matches m ON m.id = p.match_id "
                "WHERE p.client = ? ORDER BY m.id DESC LIMIT ?", (c, limit)).fetchall()
        out = []
        for r in rows:
            result = "draw" if r["winner_key"] == "draw" else ("win" if r["won"] else "lose")
            out.append({"id": r["id"], "code": r["code"], "game_no": r["game_no"], "started_at": r["started_at"],
                        "finished_at": r["finished_at"], "headline": r["headline"], "winner_key": r["winner_key"], "days": r["days"],
                        "my_seat": r["seat"], "my_name": r["name"], "my_role": r["role"], "my_result": result})
        return out

    def get(self, match_id: int, client: str | None) -> dict | None:
        """Rincian pertandingan (ResultView + `my_seat`), hanya bila `client` ikut bermain di dalamnya."""
        c = clean_client(client)
        if not c:
            return None
        with self._lock:
            row = self._db.execute(
                "SELECT m.id, m.finished_at, m.payload, p.seat FROM participants p JOIN matches m ON m.id = p.match_id "
                "WHERE m.id = ? AND p.client = ?", (int(match_id), c)).fetchone()
        if row is None:
            return None
        snap = json.loads(row["payload"])
        seat = row["seat"]
        if snap["winner_key"] == "draw":
            snap["my_result"] = "draw"
        else:
            snap["my_result"] = "win" if seat in snap["winning_seats"] else "lose"
        snap.update({"id": row["id"], "finished_at": row["finished_at"], "my_seat": seat})
        return snap

    def count(self) -> int:
        with self._lock:
            return int(self._db.execute("SELECT COUNT(*) FROM matches").fetchone()[0])


# ------------------------------------------------------------------ penyimpanan bersama proses
_DEFAULT: Store | None = None
_DEFAULT_LOCK = threading.Lock()


def default_store() -> Store:
    """Store milik proses (dibuat saat pertama dipakai agar variabel lingkungan WEREWOLF_DB yang diatur belakangan tetap terbaca)."""
    global _DEFAULT
    with _DEFAULT_LOCK:
        if _DEFAULT is None:
            _DEFAULT = Store()
        return _DEFAULT


def reset_default_store() -> None:
    """Tutup dan lupakan Store bawaan (dipakai pengujian)."""
    global _DEFAULT
    with _DEFAULT_LOCK:
        if _DEFAULT is not None:
            try:
                _DEFAULT.close()
            except Exception:
                log.exception("gagal menutup database riwayat")
        _DEFAULT = None

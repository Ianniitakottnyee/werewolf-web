"""Manager ruang (kode, pembersihan, isolasi error, deteksi koneksi) dan katalog yang dikirim ke frontend."""
import json
import re

import pytest

from app.play import api, catalog
from app.play.api import CODE_ALPHABET, Manager
from app.play.room import PRESETS, RoomError
from app.roles import ROLES

from play_helpers import FakeClock


def mgr_with_clock():
    clock = FakeClock()
    return Manager(clock=clock), clock


def playing_room(mgr):
    room = mgr.create()
    room.join("Andi", None)
    room.fill_bots()
    room.act(room.seats[0].token, {"type": "start"})
    assert room.status == "playing"
    return room


# ---------------------------------------------------------------- kode ruang
def test_codes_are_unique_and_use_the_unambiguous_alphabet():
    mgr, _ = mgr_with_clock()
    codes = [mgr.create().code for _ in range(250)]
    assert len(set(codes)) == 250
    assert all(re.fullmatch(f"[{CODE_ALPHABET}]{{5}}", c) for c in codes)
    assert not set("01OIl") & set("".join(codes))


def test_code_lookup_ignores_case_and_surrounding_space():
    mgr, _ = mgr_with_clock()
    room = mgr.create()
    assert mgr.get(room.code.lower()) is room and mgr.get(f"  {room.code} ") is room
    for bad in ("", None, "ZZZZZ", "abc"):
        with pytest.raises(RoomError) as e:
            mgr.get(bad)
        assert e.value.status == 404


# ---------------------------------------------------------------- batas & pembersihan
def test_server_full_returns_503_but_idle_empty_rooms_are_reclaimed(monkeypatch):
    monkeypatch.setattr(api, "MAX_ROOMS", 3)
    mgr, clock = mgr_with_clock()
    rooms = [mgr.create() for _ in range(3)]
    for r in rooms:
        r.join("Pemain", None)
    with pytest.raises(RoomError) as e:
        mgr.create()
    assert e.value.status == 503 and len(mgr.rooms) == 3          # ruang berisi manusia tidak dibuang paksa
    for r in rooms:
        r.leave(1)                                                    # semua manusia pergi
    clock.t += 130
    fresh = mgr.create()                                              # ruang kosong yang menganggur dibersihkan
    assert fresh.code in mgr.rooms and len(mgr.rooms) <= 3


def test_cleanup_uses_a_different_idle_limit_per_status():
    mgr, clock = mgr_with_clock()
    lobby, playing, finished = mgr.create(), playing_room(mgr), playing_room(mgr)
    lobby.join("A", None)
    finished.abort("uji")
    assert finished.status == "finished"
    for r in (lobby, playing, finished):
        r.touched = clock.t
    clock.t += 19 * 60
    mgr.cleanup()
    assert len(mgr.rooms) == 3                                        # belum ada yang melewati batas
    clock.t += 2 * 60                                                 # 21 menit: ruang selesai (20 mnt) hilang
    mgr.cleanup()
    assert finished.code not in mgr.rooms and lobby.code in mgr.rooms and playing.code in mgr.rooms
    clock.t += 10 * 60                                                # 31 menit: lobi (30 mnt) hilang
    mgr.cleanup()
    assert lobby.code not in mgr.rooms and playing.code in mgr.rooms
    clock.t += 15 * 60                                                # 46 menit: permainan (45 mnt) hilang
    mgr.cleanup()
    assert not mgr.rooms


def test_any_activity_keeps_a_room_alive():
    mgr, clock = mgr_with_clock()
    room = mgr.create()
    room.join("A", None)
    for _ in range(5):
        clock.t += 25 * 60
        room.bump()                                                   # setiap perubahan memperbarui `touched`
        mgr.cleanup()
    assert room.code in mgr.rooms


# ---------------------------------------------------------------- ticker
def test_tick_all_isolates_a_broken_room_and_aborts_it_after_five_errors(caplog):
    mgr, clock = mgr_with_clock()
    broken, healthy = playing_room(mgr), playing_room(mgr)
    phase_before = healthy.phase_id

    def boom():
        raise RuntimeError("rusak")

    broken.tick = boom
    for i in range(4):
        clock.t += 400                                                # cukup untuk melewati beberapa fase
        mgr.tick_all()
        assert broken.status == "playing" and mgr.errors[broken.code] == i + 1
    clock.t += 1
    mgr.tick_all()
    assert broken.status == "finished" and broken.last_result["win"]["key"] == "draw"
    assert "Permainan Dihentikan" in broken.last_result["win"]["headline"]
    assert mgr.errors[broken.code] == 0
    assert healthy.phase_id > phase_before                            # ruang lain tetap berjalan
    assert any("tick error" in r.message for r in caplog.records)


def test_a_healthy_tick_resets_the_error_counter():
    mgr, clock = mgr_with_clock()
    room = playing_room(mgr)
    real_tick = room.tick
    room.tick = lambda: (_ for _ in ()).throw(RuntimeError("sesekali"))
    mgr.tick_all()
    mgr.tick_all()
    assert mgr.errors[room.code] == 2
    room.tick = real_tick
    mgr.tick_all()
    assert mgr.errors[room.code] == 0 and room.status == "playing"


def test_tick_all_bumps_the_version_only_when_connection_state_changes():
    mgr, clock = mgr_with_clock()
    room = mgr.create()
    seat, token = room.join("Andi", None)
    room.touch(seat)
    mgr.tick_all()
    v = room.version
    mgr.tick_all()
    assert room.version == v                                          # pengamatan pertama & berikutnya tidak mem-bump tanpa perubahan
    clock.t += 31                                                     # melewati CONNECT_WINDOW tanpa denyut dari klien
    mgr.tick_all()
    assert room.version == v + 1
    mgr.tick_all()
    assert room.version == v + 1
    room.touch(seat)
    mgr.tick_all()
    assert room.version == v + 2


# ---------------------------------------------------------------- katalog
def _strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from _strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)


def test_catalog_is_consistent_with_the_rules_source():
    assert catalog.check() == []
    cards = catalog.role_cards()
    assert [c["name"] for c in cards] == [r.name for r in ROLES] and len(cards) == 30
    for c, r in zip(cards, ROLES):
        assert (c["faction"], c["hp"], c["votes"]) == (r.faction, r.hp, r.votes)
        assert c["max_hp"] == (r.max_hp if r.max_hp is not None else r.hp)
        assert c["tagline"] and c["skills"] and all(s["text"] for s in c["skills"])
        assert (c["win_condition"] is not None) == (r.faction == "neutral")


def test_catalog_text_is_player_facing():
    blob = list(_strings(catalog.role_cards())) + list(_strings(catalog.rules_doc()))
    assert not [s for s in blob if re.search(r"\d\.\d", s)], "pemisah desimal harus koma"
    notes = [n for c in catalog.role_cards() for n in c["notes"]]
    assert not [n for n in notes if n.strip().endswith("?")], "pertanyaan klarifikasi pengembang tidak boleh tampil ke pemain"
    assert not [s for s in blob if re.search(r"TODO|FIXME|klarifikasi", s, re.I)]


def test_rules_document_covers_every_required_section():
    doc = catalog.rules_doc()
    assert {"cycle", "win_good", "win_evil", "neutral_note", "voting", "tips", "composition", "hp_note"} <= set(doc)
    assert len(doc["cycle"]) >= 4 and all(s["title"] and s["text"] for s in doc["cycle"])
    assert doc["win_good"]["bullets"] and doc["win_evil"]["bullets"]
    assert "Daftar Role" in doc["neutral_note"]


def test_meta_exposes_timer_presets_and_limits():
    meta = catalog.meta()
    assert {p["key"]: (p["night"], p["discussion"], p["voting"]) for p in meta["timer_presets"]} == PRESETS
    assert meta["limits"]["players"] == 11 and len(meta["avatars"]) >= 11
    assert len(set(meta["avatars"])) == len(meta["avatars"])
    json.dumps(meta, ensure_ascii=False)                              # dapat diserialisasi sepenuhnya


@pytest.mark.parametrize("raw,expected", [
    ("HP 0.4", "HP 0,4"), ("1.5 dan 2.0", "1,5 dan 2,0"), ("Hari 1. Malam tiba", "Hari 1. Malam tiba"), ("tanpa angka.", "tanpa angka."),
])
def test_indonesian_decimal_separator(raw, expected):
    assert catalog._id(raw) == expected

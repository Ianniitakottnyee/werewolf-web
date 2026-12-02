"""Riwayat pertandingan: penyimpanan SQLite, hak akses per id perangkat, pemangkasan, hook Manager, dan catatan pembaruan."""
import json
import re

from app.play import catalog
from app.play.api import Manager
from app.play.room import Room
from app.play.store import Store, clean_client

from play_helpers import FakeClock, run_until

C1, C2, C3 = "client-aaaa1111", "client-bbbb2222", "client-cccc3333"


def finished_room(seed=3, clients=(C1, C2)):
    """Satu permainan penuh (pemain manusia + bot) sampai selesai; mengembalikan (room, token manusia)."""
    clock = FakeClock()
    room = Room("HIST1", clock=clock, seed=seed)
    tokens = [room.join(f"Pemain{i + 1}", None, client=c)[1] for i, c in enumerate(clients)]
    room.set_preset(room.host, "cepat")
    room.fill_bots()
    room.act(tokens[0], {"type": "start"})
    run_until(room, clock, lambda: room.status == "finished")
    return room, tokens


def expected_result(snap, seat):
    return "draw" if snap["winner_key"] == "draw" else ("win" if seat in snap["winning_seats"] else "lose")


# ---------------------------------------------------------------- id perangkat
def test_clean_client_accepts_only_safe_ascii_ids():
    assert clean_client(C1) == C1 and clean_client(f"  {C1}  ") == C1
    for bad in (None, 5, "", "pendek", "a" * 65, "id dengan spasi!", "client;drop-table", "ünicode-client-1", "client/../etc"):
        assert clean_client(bad) is None


# ---------------------------------------------------------------- penyimpanan
def test_save_list_and_get_roundtrip_without_leaking_session_tokens():
    room, tokens = finished_room()
    st = Store(":memory:")
    snap = room.result_snapshot
    mid = st.save(snap, {1: C1, 2: C2}, room.code, started_at=1.0, finished_at=2.0)
    rows = st.list_for(C1)
    assert [r["id"] for r in rows] == [mid]
    r = rows[0]
    assert r["my_seat"] == 1 and r["my_name"] == "Pemain1" and r["my_role"] == room.m.p(1).role and r["code"] == "HIST1"
    assert r["headline"] == snap["headline"] and r["days"] == snap["days"] and r["my_result"] == expected_result(snap, 1)
    for client, seat in ((C1, 1), (C2, 2)):
        full = st.get(mid, client)
        assert full["my_seat"] == seat and full["id"] == mid and full["my_result"] == expected_result(snap, seat)
        assert len(full["players"]) == 11 and all(p["role"] for p in full["players"])
        assert full["chronicle"] and full["timeline"] and "token_seats" not in full
        blob = json.dumps(full)
        assert all(t not in blob for t in tokens), "token sesi tidak boleh tersimpan di riwayat"
    assert st.list_for(C2)[0]["my_seat"] == 2


def test_only_participants_with_a_valid_client_can_read_a_match():
    room, _ = finished_room()
    st = Store(":memory:")
    mid = st.save(room.result_snapshot, {1: C1, 2: "tidak sah!"}, room.code)
    assert st.get(mid, C1) is not None
    for who in (C3, None, "bad", "tidak sah!", ""):
        assert st.get(mid, who) is None and st.list_for(who) == []
    assert st.get(mid + 99, C1) is None


def test_old_matches_are_pruned_with_their_participants():
    room, _ = finished_room()
    st = Store(":memory:", keep=3)
    ids = [st.save(room.result_snapshot, {1: C1}, "X", None, float(i)) for i in range(5)]
    assert st.count() == 3
    assert [r["id"] for r in st.list_for(C1)] == ids[::-1][:3]                  # terbaru dulu
    assert st.get(ids[0], C1) is None
    assert st._db.execute("SELECT COUNT(*) FROM participants").fetchone()[0] == 3


def test_history_persists_in_a_file_and_creates_missing_folders(tmp_path):
    room, _ = finished_room()
    path = tmp_path / "data" / "nested" / "riwayat.db"
    first = Store(path)
    mid = first.save(room.result_snapshot, {1: C1}, room.code)
    first.close()
    again = Store(path)
    assert [r["id"] for r in again.list_for(C1)] == [mid] and again.get(mid, C1)["players"]
    again.close()


def test_list_limit_is_bounded():
    room, _ = finished_room()
    st = Store(":memory:")
    for i in range(7):
        st.save(room.result_snapshot, {1: C1}, "X", None, float(i))
    assert len(st.list_for(C1, limit=3)) == 3 and len(st.list_for(C1, limit=0)) == 1 and len(st.list_for(C1, limit=10_000)) == 7


# ---------------------------------------------------------------- Manager
def run_game(room, clock, token):
    room.act(token, {"type": "start"})
    run_until(room, clock, lambda: room.status == "finished")


def test_manager_records_finished_games_only_for_players_with_a_client_id():
    store, clock = Store(":memory:"), FakeClock()
    mgr = Manager(clock=clock, store=store)
    room = mgr.create()
    t1 = room.join("A", None, client=C1)[1]
    room.join("B", None)                                                       # tanpa id perangkat: tidak tercatat
    room.set_preset(room.host, "cepat")
    room.fill_bots()
    run_game(room, clock, t1)
    rows = store.list_for(C1)
    assert len(rows) == 1 and rows[0]["code"] == room.code and rows[0]["game_no"] == room.game_no
    assert store._db.execute("SELECT COUNT(*) FROM participants").fetchone()[0] == 1
    room.act(t1, {"type": "back_to_lobby"})                                    # permainan kedua di ruang yang sama -> baris kedua
    room.fill_bots()
    run_game(room, clock, t1)
    rows = store.list_for(C1)
    assert len(rows) == 2 and rows[0]["game_no"] == rows[1]["game_no"] + 1 and rows[0]["id"] > rows[1]["id"]


def test_rooms_without_any_client_id_leave_no_history():
    store, clock = Store(":memory:"), FakeClock()
    mgr = Manager(clock=clock, store=store)
    room = mgr.create()
    t = room.join("Z", None)[1]
    room.set_preset(room.host, "cepat")
    room.fill_bots()
    run_game(room, clock, t)
    assert store.count() == 0


def test_a_player_who_left_mid_game_is_not_recorded():
    store, clock = Store(":memory:"), FakeClock()
    mgr = Manager(clock=clock, store=store)
    room = mgr.create()
    t1 = room.join("A", None, client=C1)[1]
    t2 = room.join("B", None, client=C2)[1]
    room.set_preset(room.host, "cepat")
    room.fill_bots()
    room.act(t1, {"type": "start"})
    run_until(room, clock, lambda: room.phase != "intro")
    room.act(t2, {"type": "leave"})
    run_until(room, clock, lambda: room.status == "finished")
    assert len(store.list_for(C1)) == 1 and store.list_for(C2) == []


def test_a_failing_history_store_never_breaks_the_game(monkeypatch):
    store, clock = Store(":memory:"), FakeClock()

    def boom(*a, **k):
        raise RuntimeError("disk penuh")

    monkeypatch.setattr(store, "save", boom)
    mgr = Manager(clock=clock, store=store)
    room = mgr.create()
    t = room.join("A", None, client=C1)[1]
    room.set_preset(room.host, "cepat")
    room.fill_bots()
    run_game(room, clock, t)
    assert room.status == "finished" and room.result_snapshot and store.count() == 0


# ---------------------------------------------------------------- katalog: catatan pembaruan & lore
def test_patch_notes_are_complete_sorted_and_typed():
    pn = catalog.patch_notes()
    assert pn["version"] and [k["kind"] for k in pn["kinds"]] == ["buff", "nerf", "adjust", "revamp"]
    assert [k["symbol"] for k in pn["kinds"]] == ["▲", "▼", "~", "►"]
    ats = [e["at"] for e in pn["entries"]]
    assert ats == sorted(ats, reverse=True) and len(pn["entries"]) >= 15
    for e in pn["entries"]:
        assert e["roles"] and e["title"] and e["before"] and e["after"] and e["kind"] in {"buff", "nerf", "adjust", "revamp"}
        assert not re.search(r"\d\.\d", e["title"] + e["before"] + e["after"]), "desimal harus memakai koma"
    covered = {r for e in pn["entries"] for r in e["roles"]}
    assert {"Cassel", "Dukun", "Trait", "Survivor", "Ghost", "Althea", "Penyihir", "Mata-mata", "Impostor", "Penghasut", "Bayangan", "Myth", "Legend"} <= covered
    assert catalog.meta()["patch_notes"] == pn


def test_lore_covers_every_role_with_story_and_relations():
    lore = catalog.lore()
    assert len(lore["roles"]) == 30 and [len(f["roles"]) for f in lore["factions"]] == [14, 8, 8]
    assert [s["label"] for s in lore["story"]] == ["Bagian I", "Bagian II"] and len(lore["relation_legend"]) == 3
    by = {r["name"]: r for r in lore["roles"]}
    assert all(r["paragraphs"] and r["gender"] in "LPX-" for r in lore["roles"])
    assert any("bersahabat" in x["sentence"] for x in by["Trait"]["relations"]) and any("bersahabat" in x["sentence"] for x in by["Survivor"]["relations"])
    assert [x["target"] for x in by["Cassel"]["relations"]] == ["Leluhur Penerawang"] and not by["Cassel"]["relations"][0]["target_is_role"]
    assert any(x["from"] == "Sorcerer" for x in by["Penerawang"]["mentioned_by"])
    assert catalog.check() == []

"""Lobi, penempatan pemain/bot, mesin fase, chat, dan alur kembali ke lobi."""
import pytest

from app.play import views
from app.play.core import ALL_NEUTRAL_START
from app.play.room import N_PLAYERS, POST_VOTE, PRESETS, SOUL_WINDOW, Room, RoomError, clean_name
from app.roles import ROLE_BY_NAME, ROLES
from play_helpers import FakeClock, new_room, run_until, start_game


def lobby(humans=1):
    clock = FakeClock()
    room = Room("LOBBY", clock=clock, seed=1)
    tokens = [room.join(f"P{i + 1}", None)[1] for i in range(humans)]
    return room, clock, tokens


# ---------------------------------------------------------------- lobi
def test_first_player_is_host_and_seats_fill_in_order():
    room, _, (t1,) = lobby()
    s2, t2 = room.join("Budi", None)
    assert room.host == 1 and s2 == 2
    assert room.seat_of(t1) == 1 and room.seat_of(t2) == 2 and room.seat_of("salah") is None and room.seat_of(None) is None


def test_rejoining_with_token_keeps_the_same_seat_and_updates_the_name():
    room, _, (t1,) = lobby()
    seat, tok = room.join("Nama Baru", "🦊", t1)
    assert (seat, tok) == (1, t1) and room.seats[0].name == "Nama Baru" and room.seats[0].avatar == "🦊"
    assert sum(1 for s in room.seats if s.kind == "human") == 1


def test_room_holds_at_most_11_and_humans_replace_bots():
    room, _, _ = lobby(10)
    room.fill_bots()
    assert [s.kind for s in room.seats].count("bot") == 1
    seat, _ = room.join("Pemain 11", None)                  # slot terakhir diisi bot -> manusia menggantikan bot
    assert seat == 11 and room.seats[10].kind == "human"
    with pytest.raises(RoomError) as e:
        room.join("Kelebihan", None)
    assert e.value.status == 409


def test_start_needs_full_slots_and_at_least_one_human():
    room, _, _ = lobby()
    assert room.start_blockers() and "1/11" in room.start_blockers()[0]
    with pytest.raises(RoomError):
        room.start()
    room.fill_bots()
    assert room.start_blockers() == []
    only_bots = Room("BOTS", clock=FakeClock(), seed=1)
    only_bots.fill_bots()
    assert "Minimal satu pemain manusia." in only_bots.start_blockers()
    with pytest.raises(RoomError):
        only_bots.start()


def test_fill_and_clear_bots():
    room, _, _ = lobby(3)
    room.fill_bots()
    names = [s.name for s in room.seats if s.kind == "bot"]
    assert len(names) == 8 and len(set(names)) == 8 and all(n.startswith("Bot ") for n in names)
    room.clear_bots()
    assert [s.kind for s in room.seats].count("human") == 3 and [s.kind for s in room.seats].count("bot") == 0


def test_only_the_host_can_manage_the_room():
    room, _, (t1, t2) = lobby(2)
    for body in ({"type": "start"}, {"type": "bots_fill"}, {"type": "bots_clear"}, {"type": "kick", "seat": 1},
                 {"type": "settings", "timer_preset": "santai"}):
        with pytest.raises(RoomError) as e:
            room.act(t2, body)
        assert e.value.status == 403
    room.act(t1, {"type": "settings", "timer_preset": "santai"})
    assert room.preset == "santai" and room.timers() == dict(zip(("night", "discussion", "voting"), PRESETS["santai"]))
    with pytest.raises(RoomError):
        room.act(t1, {"type": "settings", "timer_preset": "ngawur"})


def test_kick_removes_the_player_and_invalidates_their_token():
    room, _, (t1, t2) = lobby(2)
    room.act(t1, {"type": "kick", "seat": 2})
    assert room.seat_of(t2) is None and room.seats[1].kind == "empty"
    with pytest.raises(RoomError):
        room.act(t1, {"type": "kick", "seat": 1})                # tidak bisa menendang diri sendiri
    with pytest.raises(RoomError):
        room.act(t1, {"type": "kick", "seat": 5})                # slot kosong


def test_invalid_or_missing_token_is_rejected():
    room, _, _ = lobby()
    for tok in (None, "", "ngawur"):
        with pytest.raises(RoomError) as e:
            room.act(tok, {"type": "start"})
        assert e.value.status == 401
    room, _, (t1,) = lobby()
    with pytest.raises(RoomError):
        room.act(t1, {"type": "tidak-ada"})


def test_names_are_sanitised():
    assert clean_name("  Andi   Budi  ") == "Andi Budi"
    assert clean_name("") == "Pemain" and clean_name(None) == "Pemain" and clean_name("   ") == "Pemain"
    assert len(clean_name("x" * 100)) == 16


def test_cannot_rename_or_join_new_players_during_a_game():
    room, clock, tokens = start_game(seed=3)
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "rename", "name": "Baru"})
    with pytest.raises(RoomError) as e:
        room.join("Terlambat", None)
    assert e.value.status == 409
    assert room.join("Pemain1", None, tokens[0])[0] == 1       # pemain lama boleh sambung ulang


def test_connection_state_uses_last_seen_time():
    room, clock, (t1, t2) = lobby(2)
    assert all(s["connected"] for s in views.slots_view(room)[:2])
    clock.t += views.CONNECT_WINDOW + 1
    room.touch(1)
    slots = views.slots_view(room)
    assert slots[0]["connected"] and not slots[1]["connected"] and not slots[2]["connected"]


# ---------------------------------------------------------------- komposisi
def test_start_composition_follows_the_11_player_rules_for_many_seeds():
    seen = set()
    for seed in range(300):
        room, _, tokens = new_room(seed, humans=1)
        room.act(tokens[0], {"type": "start"})
        roles = [x.role for x in room.m.players]
        seen.update(roles)
        assert len(roles) == N_PLAYERS and len(set(roles)) == N_PLAYERS          # tanpa role ganda
        counts = {"good": 0, "evil": 0, "neutral": 0}
        for r in roles:
            counts[ROLE_BY_NAME[r].faction] += 1
        assert counts == {"good": 6, "evil": 3, "neutral": 2}
        assert "Penerawang" in roles and "Sorcerer" in roles
        assert "Legend" not in roles                                             # Legend hanya lewat rekrutmen Myth
        assert [x.seat for x in room.m.players] == list(range(1, 12))
    assert seen == {r.name for r in ROLES} - {"Legend"}                          # semua role pernah keluar


def test_initial_attributes_come_from_the_role_catalog():
    room, _, tokens = new_room(7)
    room.act(tokens[0], {"type": "start"})
    for x in room.m.players:
        r = ROLE_BY_NAME[x.role]
        assert x.hp == round(r.hp * 10) and x.max_hp == round((r.max_hp if r.max_hp is not None else r.hp) * 10)
        assert x.votes == r.votes and x.faction == r.faction and x.alive and not x.revealed
    assert set(ALL_NEUTRAL_START) == {r.name for r in ROLES if r.faction == "neutral"} - {"Legend"}


def test_same_seed_gives_the_same_game():
    logs = []
    for _ in range(2):
        room, clock, tokens = start_game(seed=11)
        run_until(room, clock, lambda: room.status == "finished")
        logs.append((room.m.winner["key"], [e["text"] for e in room.m.events]))
    assert logs[0] == logs[1]


# ---------------------------------------------------------------- mesin fase
ALLOWED = {
    ("night", "collect"): {("night", "soul")},
    ("night", "soul"): {("morning", ""), ("finished", "")},
    ("morning", ""): {("discussion", "")},
    ("discussion", ""): {("voting", "")},
    ("voting", ""): {("vote_review", "")},
    ("vote_review", ""): {("vote_result", ""), ("voting", ""), ("finished", "")},
    ("vote_result", ""): {("post_vote", "")},
    ("post_vote", ""): {("night", "collect"), ("finished", "")},
}


def observe(room, clock, step=0.5, limit=300_000):
    """Jalankan sampai selesai; kembalikan daftar (fase, sub, waktu_mulai, total_durasi)."""
    seq = []
    n = 0
    while room.status == "playing" and n < limit:
        key = (room.phase, room.sub if room.phase == "night" else "")
        if not seq or seq[-1][:2] != key or seq[-1][4] != room.phase_id:
            seq.append((*key, clock.t, room.total, room.phase_id))
        clock.t += step
        room.tick()
        n += 1
    seq.append(("finished", "", clock.t, None, room.phase_id))
    return seq


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_phase_order_is_always_legal_and_windows_are_fixed(seed):
    room, clock, _ = start_game(seed=seed)
    seq = observe(room, clock)
    assert room.status == "finished"
    for a, b in zip(seq, seq[1:]):
        if a[:2] == b[:2]:                                    # fase yang sama berulang (voting ulang karena Hakim/Penghasut)
            assert a[0] == "voting"
            continue
        assert b[:2] in ALLOWED[a[:2]], f"transisi ilegal {a[:2]} -> {b[:2]}"
    for i, cur in enumerate(seq[:-1]):
        nxt = seq[i + 1]
        if cur[:2] == ("night", "soul"):
            assert cur[3] == SOUL_WINDOW and abs((nxt[2] - cur[2]) - SOUL_WINDOW) <= 0.6      # selalu tetap, ada/tidak Soulweaver
        if cur[0] == "post_vote":
            assert cur[3] == POST_VOTE and abs((nxt[2] - cur[2]) - POST_VOTE) <= 0.6          # selalu tetap, ada/tidak Impostor
        if cur[:2] == ("night", "collect"):
            assert cur[3] == PRESETS["cepat"][0]


def test_every_night_has_a_soul_stage_even_without_a_soulweaver():
    room, clock, _ = start_game(seed=5)
    seq = observe(room, clock)
    nights = sum(1 for s in seq if s[:2] == ("night", "collect"))
    souls = sum(1 for s in seq if s[:2] == ("night", "soul"))
    assert nights == souls and nights >= 1


def test_phase_labels_exist_for_every_phase():
    from app.play.room import PHASE_LABEL
    room, clock, _ = start_game(seed=6)
    seen = {s[0] for s in observe(room, clock)}
    assert seen <= set(PHASE_LABEL)


def test_humans_who_do_nothing_never_block_the_game():
    room, clock, _ = start_game(seed=8, humans=3)
    run_until(room, clock, lambda: room.status == "finished")
    assert room.m.winner is not None and room.m.winner["key"]


def test_six_quiet_days_end_in_a_draw():
    room, clock, _ = start_game(seed=2)
    room.quiet, room.last_alive = 5, len(room.m.alive())
    room._end_day()
    assert room.status == "finished" and room.m.winner["key"] == "draw"


def test_a_day_with_deaths_resets_the_quiet_counter():
    room, clock, _ = start_game(seed=2)
    room.quiet, room.last_alive = 5, len(room.m.alive()) + 1
    room._end_day()
    assert room.status == "playing" and room.quiet == 0 and room.phase == "night"


def test_abort_ends_a_broken_game_as_a_draw():
    room, _, _ = start_game(seed=2)
    room.abort("uji")
    assert room.status == "finished" and room.m.winner["key"] == "draw" and room.m.winner["headline"] == "Permainan Dihentikan"


# ---------------------------------------------------------------- keluar & kembali ke lobi
def test_leaving_during_a_game_turns_the_seat_into_a_bot_and_moves_host():
    room, clock, (t1, t2) = start_game(seed=4, humans=2)
    seat1 = room.seat_of(t1)
    room.act(t1, {"type": "leave"})
    assert room.seats[seat1 - 1].kind == "bot" and room.m.p(seat1).is_bot
    assert room.seat_of(t1) is None
    assert room.host == room.seat_of(t2)
    run_until(room, clock, lambda: room.status == "finished")        # game tetap selesai


def test_leaving_the_lobby_frees_the_seat():
    room, _, (t1, t2) = lobby(2)
    room.act(t1, {"type": "leave"})
    assert room.seats[0].kind == "empty" and room.host == 2


def test_back_to_lobby_keeps_humans_drops_bots_and_keeps_the_result():
    room, clock, (t1, t2) = start_game(seed=3, humans=2)
    with pytest.raises(RoomError):
        room.act(t1, {"type": "back_to_lobby"})                       # game masih berjalan
    room.abort("uji")
    room.act(t2, {"type": "back_to_lobby"})
    assert room.status == "lobby" and room.m is None and room.phase == "lobby"
    assert [s.kind for s in room.seats].count("bot") == 0 and len(room.humans()) == 2
    v1, v2 = views.room_view(room, t1), views.room_view(room, t2)
    assert v1["last_result"]["my_result"] == "draw" and v2["last_result"] is not None
    assert v1["game"] is None and v1["status"] == "lobby" and v1["can_start"] is False
    newcomer = room.join("Baru", None)[1]
    assert views.room_view(room, newcomer)["last_result"] is None     # hasil hanya untuk yang ikut main
    room.act(t1, {"type": "back_to_lobby"})                           # panggilan kedua tidak merusak apa pun
    assert room.status == "lobby"


def test_a_second_game_can_start_after_returning_to_the_lobby():
    room, clock, (t1,) = start_game(seed=3)
    first = room.game_no
    room.abort("uji")
    room.act(t1, {"type": "back_to_lobby"})
    room.act(t1, {"type": "bots_fill"})
    room.act(t1, {"type": "start"})
    assert room.status == "playing" and room.game_no == first + 1 and room.m.day == 1
    run_until(room, clock, lambda: room.status == "finished")
    assert views.room_view(room, t1)["game"]["result"]["game_no"] == first + 1


# ---------------------------------------------------------------- chat
def test_chat_channels_follow_phase_and_life_state():
    room, clock, tokens = start_game(seed=9)
    m = room.m
    alive, dead_seat = 1, 2
    m.kill(dead_seat, ["uji"])
    assert room.phase == "night" and room.allowed_channels(alive) == []             # malam: tidak ada obrolan umum
    assert room.allowed_channels(dead_seat) == ["dead"]
    for ph in ("morning", "discussion", "voting", "vote_review", "vote_result", "post_vote"):
        room.phase = ph
        assert room.allowed_channels(alive) == ["all"], ph
        assert room.allowed_channels(dead_seat) == ["dead"], ph
    evil = next(x.seat for x in m.players if x.faction == "evil" and x.alive and x.seat != dead_seat)
    good = next(x.seat for x in m.players if x.faction == "good" and x.alive and x.seat != dead_seat)
    room.phase = "night"
    assert room.allowed_channels(evil) == []                                         # belum saling kenal di malam 1
    m.evil_known = True
    assert room.allowed_channels(evil) == ["evil"] and room.allowed_channels(good) == []
    room.phase = "discussion"
    assert room.allowed_channels(evil) == ["all"]


def test_say_enforces_channels_rate_limit_and_text_rules():
    room, clock, tokens = start_game(seed=9)
    seat = room.seat_of(tokens[0])
    with pytest.raises(RoomError) as e:
        room.act(tokens[0], {"type": "chat", "text": "halo", "channel": "all"})     # malam
    assert e.value.status == 403
    room.phase = "discussion"
    room.act(tokens[0], {"type": "chat", "text": "  halo   semua  " + "x" * 300, "channel": "all"})
    msg = room.chat[-1]
    assert msg["seat"] == seat and msg["text"].startswith("halo semua x") and len(msg["text"]) == 200
    clock.t += 0.1
    with pytest.raises(RoomError) as e:
        room.act(tokens[0], {"type": "chat", "text": "lagi", "channel": "all"})
    assert e.value.status == 429
    clock.t += 1
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "chat", "text": "   ", "channel": "all"})
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "chat", "text": "bocor", "channel": "evil" if room.m.p(seat).faction != "evil" else "dead"})
    room.act(tokens[0], {"type": "chat", "text": "ok", "channel": "all"})


# ---------------------------------------------------------------- validasi aksi di server
def test_game_actions_are_validated_by_the_server():
    room, clock, tokens = start_game(seed=12, humans=1)
    seat = room.seat_of(tokens[0])
    me = room.m.p(seat)
    others = [x.seat for x in room.m.players if x.seat != seat]
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "submit", "prompt_id": "bukan-aksi", "targets": [others[0]]})
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "submit", "prompt_id": "vote", "targets": [others[0]]})      # bukan fase voting
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "submit", "prompt_id": "impostor_kill", "targets": [others[0]]})
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "submit", "prompt_id": "claw", "targets": ["x"]})
    if me.faction != "evil":
        with pytest.raises(RoomError):
            room.act(tokens[0], {"type": "submit", "prompt_id": "claw", "targets": [others[0]]})  # kemampuan tim lain
    room.m.kill(seat, ["uji"])
    for prompt in views.room_view(room, tokens[0])["game"]["prompts"]:
        assert prompt["id"] == "ghost_attack"                          # pemain mati hanya boleh Ghost


def test_dead_players_cannot_vote():
    room, clock, tokens = start_game(seed=12, humans=1)
    seat = room.seat_of(tokens[0])
    run_until(room, clock, lambda: room.phase == "voting")
    others = [x.seat for x in room.m.alive() if x.seat != seat]
    room.m.kill(seat, ["uji"])                                         # dimatikan setelah malam, jadi tidak bisa dihidupkan Soulweaver
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "submit", "prompt_id": "vote", "targets": [others[0]]})
    assert views.room_view(room, tokens[0])["game"]["prompts"] == []

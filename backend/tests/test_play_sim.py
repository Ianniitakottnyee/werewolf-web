"""Simulasi permainan penuh: invarian state, kerahasiaan antar pemain, kontrak prompt, dan ketahanan input."""
import collections
import random

import pytest

from app.play import views
from app.play.core import HEADLINES
from app.play.room import RoomError
from play_helpers import (assert_noninterference, assert_view_safe, auto_act, check_invariants, run_until, start_game)

ACCEPTED_REFUSALS = ("Mata-mata yang identitasnya belum terungkap",)         # Impostor memilih Mata-mata: ditolak sesuai aturan


def play(room, clock, step=0.5, limit=200_000, each=None):
    n = 0
    while room.status == "playing" and n < limit:
        clock.t += step
        room.tick()
        n += 1
        check_invariants(room)
        if each:
            each(n)
    assert room.status == "finished", f"permainan macet di fase {room.phase} hari {room.m.day}"
    return n


def test_games_with_idle_humans_always_finish_and_keep_invariants():
    outcomes = collections.Counter()
    for seed in range(1, 61):
        room, clock, _ = start_game(seed=seed, humans=1)
        play(room, clock)
        win = room.m.winner
        assert win["key"] in HEADLINES and win["headline"] and room.m.day <= 40
        assert all(w in range(1, 12) for w in win["winners"])
        outcomes[win["key"]] += 1
    assert outcomes["good"] and outcomes["evil"]                               # kedua tim bisa menang
    assert len(outcomes) >= 4                                                   # dan beberapa kemenangan netral juga tercapai


@pytest.mark.parametrize("seeds", [range(1, 7), range(100, 106)])
def test_three_humans_play_without_secret_leaks_or_refused_prompts(seeds):
    refused = []
    checked = 0
    for seed in seeds:
        room, clock, tokens = start_game(seed=seed, humans=3)
        rng = random.Random(seed)

        def each(n):
            nonlocal checked
            if n % 3 == 0:
                for tok in tokens:
                    refused.extend(auto_act(room, tok, rng))
            if n % 17 == 0:
                for tok in tokens:
                    assert_view_safe(room, tok)
                    checked += assert_noninterference(room, tok, rng, tries=2)

        play(room, clock, each=each)
        for tok in tokens:
            assert_view_safe(room, tok)
    unexpected = [e for e in refused if not any(k in e for k in ACCEPTED_REFUSALS)]
    assert not unexpected, f"server menolak prompt yang ia tawarkan sendiri: {unexpected[:5]}"
    assert checked > 100


def test_five_humans_each_see_only_their_own_secrets_every_phase():
    room, clock, tokens = start_game(seed=7, humans=5)
    rng = random.Random(7)
    seen_phases = set()

    def each(n):
        if n % 5 == 0:
            for tok in tokens:
                auto_act(room, tok, rng)
        if n % 9 == 0:
            seen_phases.add((room.phase, room.sub))
            for tok in tokens:
                assert_view_safe(room, tok)

    play(room, clock, each=each)
    assert {"night", "morning", "discussion", "voting"} <= {p for p, _ in seen_phases}


JUNK = [None, "", "x", "1", 1, -1, 0, 99, 10 ** 12, 1.5, True, False, [], [1], [1, 1], [[1]], ["a"], {"a": 1}, [None], "Δ" * 50, [2, 3, 4, 5, 6]]
TYPES = ["submit", "chat", "leave", "kick", "start", "rename", "settings", "bots_fill", "bots_clear", "back_to_lobby", None, 5, "SUBMIT", "", {}]
PIDS = ["vote", "override", "trial", "cancel", "detect_pick", "impostor_kill", "claw", "sorc_attack", "sorc_divine", "divine", "heal", "protect",
        "revive", "revive@inh", "divine@inh", "potion_make", "drain", "recruit", "dream", "sacrifice", "attach", "shadow_attach", "x@y", "@", "", None, 3]
KEYS = ["type", "prompt_id", "targets", "option", "flags", "skip", "text", "channel", "seat", "name", "timer_preset", "avatar"]


def test_garbage_requests_only_ever_raise_room_error():
    """Klien nakal: isi aksi sembarang di setiap fase tidak boleh menimbulkan error selain RoomError atau merusak game."""
    calls = 0
    for seed in range(1, 13):
        room, clock, tokens = start_game(seed=seed, humans=3)
        rng = random.Random(seed)
        n = 0
        while room.status == "playing" and n < 60_000:
            clock.t += 0.5
            room.tick()
            n += 1
            if n % 3 == 0:
                for tok in tokens:
                    auto_act(room, tok, rng)
            if n % 2 == 0:
                body = {k: rng.choice(JUNK) for k in rng.sample(KEYS, rng.randint(0, 8))}
                body["type"] = rng.choice(TYPES) if rng.random() < 0.5 else "submit"
                if rng.random() < 0.6:
                    body["prompt_id"] = rng.choice(PIDS)
                if rng.random() < 0.5 and body["type"] == "submit":
                    body["targets"] = rng.choice([[rng.randint(-2, 13)], [rng.randint(1, 11), rng.randint(1, 11)], rng.choice(JUNK)])
                calls += 1
                try:
                    room.act(rng.choice(tokens + ["salah", None]), body)
                except RoomError:
                    pass
            check_invariants(room)
            views.room_view(room, tokens[0])                                 # view harus selalu bisa dibangun
        assert room.status == "finished"
    assert calls > 4_000


def test_human_who_never_acts_still_gets_a_valid_result():
    room, clock, tokens = start_game(seed=3, humans=2)
    play(room, clock)
    for tok in tokens:
        res = views.room_view(room, tok)["game"]["result"]
        assert res["players"] and res["headline"] and res["my_result"] in ("win", "lose", "draw")

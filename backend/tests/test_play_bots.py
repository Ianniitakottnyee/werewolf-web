"""Bot: hanya memakai informasi yang sah bagi kursinya dan selalu mengirim aksi yang diterima server."""
import random

from app.play import bots, day
from app.play import room as room_mod
from play_helpers import hidden_pairs, start_game, swapped_twin


def decisions(room, seat: int, seed: int):
    """Keputusan bot di fase saat ini, dengan RNG yang sama bila `seed` sama. 'n/a' bila bot tak punya keputusan."""
    m, x, rng = room.m, room.m.p(seat), random.Random(seed)
    if room.phase == "night" and room.sub == "collect" and (x.alive or x.role == "Ghost"):
        return bots.night_choices(m, x, rng)
    if room.phase == "night" and room.sub == "soul" and x.alive:
        return bots.soul_choice(m, x, room.soul_dead, rng)
    if room.phase in ("morning", "discussion") and x.alive:
        return bots.chat_line(m, x, rng)
    if room.phase == "voting" and x.alive and m.vote and m.vote.stage == "voting":
        return bots.vote_choice(m, x, rng)
    if room.phase == "vote_review" and x.alive and m.vote:
        return bots.special_choice(m, x, rng)
    if room.phase == "post_vote" and x.alive and x.role == "Impostor" and day.impostor_targets(m, x):
        return bots.impostor_choice(m, x, rng)
    return "n/a"


def test_bots_never_use_information_they_are_not_entitled_to():
    """Menukar rahasia dua pemain yang tidak boleh diketahui sebuah bot tidak boleh mengubah keputusannya."""
    checked, phases = 0, set()
    for seed in range(1, 6):
        room, clock, _ = start_game(seed=seed, humans=1)
        rng = random.Random(seed)
        n = 0
        while room.status == "playing" and n < 200_000:
            clock.t += 0.5
            room.tick()
            n += 1
            if n % 23 or room.status != "playing":
                continue
            for seat in rng.sample([x.seat for x in room.m.players if x.is_bot], 3):
                base = decisions(room, seat, n)
                if base == "n/a":
                    continue
                pairs = hidden_pairs(room, seat)
                rng.shuffle(pairs)
                for a, b in pairs[:1]:
                    after = decisions(swapped_twin(room, a, b), seat, n)
                    assert after == base, (f"bot seat {seat} ({room.m.p(seat).role}) memakai rahasia seat {a} "
                                           f"({room.m.p(a).role}) / {b} ({room.m.p(b).role}) di fase {room.phase}/{room.sub}")
                    checked += 1
                    phases.add((room.phase, room.sub if room.phase == "night" else ""))
    assert checked > 150
    assert {("night", "collect"), ("voting", ""), ("discussion", "")} <= phases


def test_bot_night_actions_are_always_accepted_by_the_server(monkeypatch):
    """Bot memilih dari prompt yang sah; aksi yang ditolak server berarti strategi bot tidak sinkron dengan aturan."""
    rejected, accepted = [], 0
    real = room_mod.submit_night

    def spy(m, p, sid, payload, *a, **k):
        nonlocal accepted
        try:
            out = real(m, p, sid, payload, *a, **k)
            accepted += p.is_bot
            return out
        except ValueError as e:
            if p.is_bot:
                rejected.append(f"{p.role}/{sid}: {e}")
            raise

    monkeypatch.setattr(room_mod, "submit_night", spy)
    for seed in range(1, 31):
        room, clock, _ = start_game(seed=seed, humans=1)
        n = 0
        while room.status == "playing" and n < 200_000:
            clock.t += 0.5
            room.tick()
            n += 1
    assert accepted > 500
    assert not rejected, f"{len(rejected)} aksi bot ditolak, contoh: {rejected[:5]}"

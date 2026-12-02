"""Pembantu bersama untuk tes mode bermain (app/play)."""
from __future__ import annotations

import copy
import json
import random

from app.play import views
from app.play.abilities import submit_night
from app.play.core import Match, P, init_status, t
from app.play.night import resolve_night
from app.play.room import INTRO_SECONDS, Room, RoomError
from app.roles import ROLE_BY_NAME

FILLER = "Warga Desa Wanita"        # tidak punya aksi malam


# ---------------------------------------------------------------- Match langsung (tes aturan)
def make_match(roles: list[str], seed: int = 1) -> Match:
    """Match dengan role persis seperti daftar (seat 1..n). HP dalam persepuluh, sama seperti Room.start."""
    players = []
    for i, role in enumerate(roles, 1):
        r = ROLE_BY_NAME[role]
        players.append(P(i, f"P{i}", "🐺", True, role, role, r.faction, t(r.hp),
                         t(r.max_hp if r.max_hp is not None else r.hp), r.votes, st=init_status(role)))
    return Match(players, seed)


def pad(roles: list[str], n: int = 11) -> list[str]:
    return list(roles) + [FILLER] * (n - len(roles))


def night(m: Match, *actions, soul=None) -> dict:
    """Kirim aksi malam lalu selesaikan malam. Aksi: (seat, id, targets=[], option=None, flags=[])."""
    m.intents, m.instant = {}, {}
    for seat, sid, *rest in actions:
        targets = rest[0] if len(rest) > 0 else []
        option = rest[1] if len(rest) > 1 else None
        flags = rest[2] if len(rest) > 2 else []
        submit_night(m, m.p(seat), sid, {"targets": list(targets), "option": option, "flags": list(flags)})
    return resolve_night(m, soul=soul)


# ---------------------------------------------------------------- Room (tes alur & view)
class FakeClock:
    def __init__(self, start: float = 1000.0):
        self.t = start

    def __call__(self) -> float:
        return self.t


def new_room(seed: int = 1, humans: int = 1, preset: str = "cepat", fill: bool = True):
    """Room dengan jam palsu. Mengembalikan (room, clock, [token manusia])."""
    clock = FakeClock()
    room = Room("TEST1", clock=clock, seed=seed)
    tokens = [room.join(f"Pemain{i + 1}", None)[1] for i in range(humans)]
    room.set_preset(room.host, preset)
    if fill:
        room.fill_bots()
    return room, clock, tokens


def start_game(seed: int = 1, humans: int = 1, preset: str = "cepat", skip_intro: bool = True):
    """Mulai permainan. Secara bawaan layar pembagian peran (fase intro) dilewati sehingga langsung masuk malam 1."""
    room, clock, tokens = new_room(seed, humans, preset)
    room.act(tokens[0], {"type": "start"})
    if skip_intro:
        assert room.phase == "intro"
        clock.t += INTRO_SECONDS + 0.1
        room.tick()
        assert room.phase == "night"
    return room, clock, tokens


def run_until(room: Room, clock: FakeClock, pred, step: float = 0.5, limit: int = 200_000) -> int:
    n = 0
    while not pred() and n < limit:
        clock.t += step
        room.tick()
        n += 1
    assert pred(), f"kondisi tidak tercapai (fase={room.phase}, status={room.status}, hari={room.m.day if room.m else None})"
    return n


def auto_act(room: Room, token: str, rng: random.Random) -> list[str]:
    """Mainkan semua prompt terbuka milik pemain manusia (acak tapi sah), seperti klien sungguhan.
    Mengembalikan pesan error server untuk aksi yang DITAWARKAN server sendiri (idealnya kosong)."""
    errors: list[str] = []
    g = views.room_view(room, token)["game"]
    if not g:
        return errors
    for p in g["prompts"]:
        if p["status"] != "open":
            continue
        body = {"type": "submit", "prompt_id": p["id"]}
        if p["kind"] == "confirm":
            body["skip"] = p["group"] == "night" and rng.random() < 0.5          # aksi siang tidak punya tombol "lewati"
        elif p["kind"] == "pick":
            if not p["targets"]:
                continue
            k = rng.randint(max(1, p["min"]), max(1, p["max"]))
            body["targets"] = rng.sample(p["targets"], min(k, len(p["targets"])))
            if rng.random() < 0.2 and not p["required"] and p["group"] == "night":
                body["skip"] = True
        else:
            opts = [o for o in p["options"] if not o.get("disabled")]
            if not opts:
                continue
            o = rng.choice(opts)
            body["option"] = o["value"]
            if o.get("needs_target") and p["targets"]:
                body["targets"] = [rng.choice(p["targets"])]
        try:
            room.act(token, body)
        except RoomError as e:
            errors.append(f"{g['me']['role']}/{p['id']}: {e}")
    if g["me"]["alive"] and g["chat_channels"] and rng.random() < 0.08:
        try:
            room.act(token, {"type": "chat", "text": "halo semua", "channel": rng.choice(g["chat_channels"])})
        except RoomError:
            pass
    return errors


# ---------------------------------------------------------------- invarian & kerahasiaan
EVIL_ONLY_PROMPTS = {"claw", "sorc_attack", "sorc_divine", "greed_attack", "ghost_attack", "ghost_suicide", "dukun_attack", "release",
                     "shadow_attach", "shadow_transfer", "impostor_kill"}
SECRET_FIELDS = ("role", "orig_role", "faction", "hp", "max_hp", "votes", "st")


def entitled(room: Room, viewer: int, target: int) -> bool:
    """Apakah `viewer` boleh tahu role `target`? (aturan dipakai oracle tes; sengaja ditulis ulang, bukan memanggil views)."""
    m = room.m
    x, v = m.p(target), m.p(viewer)
    if viewer == target or m.winner or x.revealed:
        return True
    return target in m.knowledge[viewer]


def expected_role(room: Room, viewer: int, target: int):
    """Role yang seharusnya tampil: role sebenarnya bila publik/diri sendiri, selain itu apa yang dulu diketahui
    (catatan pengetahuan bisa basi, mis. rekan yang kemudian direkrut Myth)."""
    m = room.m
    x = m.p(target)
    if viewer == target or m.winner:
        return x.role
    if x.revealed:
        cover = x.st.get("cover_role")           # Bayangan yang berpindah tampil publik sebagai role tubuh yang diambil alih
        if cover and m.knowledge[viewer].get(target) == x.role:
            return x.role                        # kecuali bagi rekan Tim Jahat yang memang mengenalnya
        return cover or x.role
    return m.knowledge[viewer].get(target)


def check_invariants(room: Room) -> None:
    """Invarian state yang harus selalu benar di antara dua tick."""
    m = room.m
    for x in m.players:
        if x.alive:
            assert x.hp >= 1, f"pemain hidup dengan HP {x.hp}: seat {x.seat} {x.role}"
            assert x.hp <= x.max_hp, f"HP melebihi maksimal: seat {x.seat} {x.role} {x.hp}>{x.max_hp}"
        else:
            assert x.hp == 0, f"pemain mati dengan HP {x.hp}: seat {x.seat} {x.role}"
    assert len({x.seat for x in m.players}) == 11


def assert_view_safe(room: Room, token: str) -> dict:
    """Pemeriksaan keamanan satu view: tanpa token, HP lawan tersembunyi, role sesuai hak, kanal & prompt benar."""
    view = views.room_view(room, token)
    blob = json.dumps(view, ensure_ascii=False)
    for s in room.seats:
        if s.token:
            assert s.token not in blob, "token pemain bocor ke JSON view"
    g = view["game"]
    if not g or not room.m:
        return view
    m = room.m
    me = view["me"]["seat"]
    playing = room.status == "playing"
    if playing:
        assert g["result"] is None
    for pl in g["players"]:
        x = m.p(pl["seat"])
        if playing and pl["seat"] != me:
            assert pl["hp"] is None, "HP pemain lain bocor"
        if entitled(room, me, pl["seat"]):
            assert pl["role"] == expected_role(room, me, pl["seat"])
        else:
            assert pl["role"] is None and pl["role_faction"] is None, f"role seat {pl['seat']} bocor ke seat {me}"
    assert g["me"]["role"] == m.p(me).role
    for a in g["me"]["allies"]:
        if a["role"] is not None:                       # "Target menempel" milik Bayangan hanya menunjuk kursi, bukan role
            assert entitled(room, me, a["seat"]) and a["role"] == expected_role(room, me, a["seat"])
    viewer = m.p(me)
    for p in g["prompts"]:
        if viewer.faction != "evil":
            assert p["id"].split("@")[0] not in EVIL_ONLY_PROMPTS, f"prompt jahat dikirim ke non-jahat: {p['id']}"
    for c in g["chat"]:
        if not m.winner:
            if c["channel"] == "dead":
                assert not viewer.alive
            if c["channel"] == "evil":
                infiltrator = viewer.role == "Mata-mata" and viewer.seat in m.spy_fake        # Mata-mata penyusup membaca anonim
                assert (viewer.faction == "evil" and viewer.orig_role != "Althea") or infiltrator
    return view


def diff_paths(a, b, path=""):
    """Daftar (jalur, nilai_a, nilai_b) tempat dua struktur JSON berbeda."""
    if type(a) is not type(b):
        yield path, a, b
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                yield f"{path}/{k}", a.get(k), b.get(k)
            else:
                yield from diff_paths(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list):
        if len(a) != len(b):
            yield path, a, b
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                yield from diff_paths(x, y, f"{path}[{i}]")
    elif a != b:
        yield path, a, b


def _weight(x):
    """Bobot suara efektif: total suara per target sengaja terlihat oleh semua pemain."""
    return (x.votes + x.st.get("trait_vote", 0), bool(x.st.get("althea", {}).get("vote")))


def hidden_pairs(room: Room, seat: int) -> list[tuple[int, int]]:
    """Pasangan pemain yang rahasianya TIDAK boleh diketahui `seat` dan bisa ditukar tanpa mengubah hal yang memang
    publik (status hidup, bobot suara)."""
    m = room.m
    hidden = [x.seat for x in m.players if x.seat != seat and not entitled(room, seat, x.seat)]
    return [(a, b) for i, a in enumerate(hidden) for b in hidden[i + 1:]
            if m.p(a).alive == m.p(b).alive and m.p(a).role != m.p(b).role and _weight(m.p(a)) == _weight(m.p(b))]


def swapped_twin(room: Room, a: int, b: int) -> Room:
    """Salinan ruang dengan seluruh rahasia pemain a dan b saling ditukar."""
    twin = copy.deepcopy(room)
    pa, pb = twin.m.p(a), twin.m.p(b)
    for f in SECRET_FIELDS:
        va, vb = getattr(pa, f), getattr(pb, f)
        setattr(pa, f, vb)
        setattr(pb, f, va)
    return twin


def assert_noninterference(room: Room, token: str, rng: random.Random, tries: int = 3) -> int:
    """Uji non-interferensi: menukar informasi rahasia dua pemain yang TIDAK boleh diketahui viewer tidak boleh
    mengubah view viewer sedikit pun. Mengembalikan jumlah pasangan yang diuji."""
    seat = room.seat_of(token)
    base = json.dumps(views.room_view(room, token), sort_keys=True, ensure_ascii=False)
    pairs = hidden_pairs(room, seat)
    rng.shuffle(pairs)
    tested = 0
    for a, b in pairs[:tries]:
        twin = swapped_twin(room, a, b)
        after = json.dumps(views.room_view(twin, token), sort_keys=True, ensure_ascii=False)
        if after != base:
            delta = list(diff_paths(json.loads(base), json.loads(after)))[:5]
            raise AssertionError(f"view seat {seat} ({room.m.p(seat).role}) berubah saat rahasia seat {a} "
                                 f"({room.m.p(a).role}) & {b} ({room.m.p(b).role}) ditukar pada fase {room.phase}/{room.sub}: {delta}")
        tested += 1
    return tested

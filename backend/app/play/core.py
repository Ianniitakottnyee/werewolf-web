"""Inti state permainan Werewolf 11 pemain (mode bermain).

HP disimpan sebagai bilangan bulat dalam persepuluh (1.0 HP = 10) agar tidak ada galat
floating point. Modul ini hanya berisi state, helper kematian (cascade) dan evaluasi
kemenangan; kemampuan malam ada di night.py dan voting di day.py.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..roles import ROLE_BY_NAME

GOOD, EVIL, NEUTRAL = "good", "evil", "neutral"
FACTION_LABEL = {GOOD: "Tim Baik", EVIL: "Tim Jahat", NEUTRAL: "Netral"}
ALL_NEUTRAL_START = ["Penipu", "Vampir", "Myth", "Survivor", "Trait", "Althea", "Cassel"]  # Legend hanya lewat rekrut


def t(x: float) -> int:
    """Desimal -> persepuluh."""
    return int(round(x * 10))


def fl(x: int) -> float:
    return round(x / 10, 1)


@dataclass
class P:
    seat: int
    name: str
    avatar: str
    is_bot: bool
    role: str
    orig_role: str
    faction: str
    hp: int
    max_hp: int
    votes: int
    alive: bool = True
    revealed: bool = False
    st: dict = field(default_factory=dict)


def init_status(role: str) -> dict:
    u: dict[str, int] = {}
    st: dict = {"uses": u}
    one = {"Warga Desa Pria": "detect", "Warga Desa Wanita": "override", "Hakim": "trial", "Dream Maker": "dream",
           "Soulweaver": "revive", "Victim": "sacrifice", "Penghasut": "cancel", "Survivor": "redirect"}
    if role in one:
        u[one[role]] = 1
    if role == "Bayangan":
        u.update(attach=1, transfer=1)
    if role == "Myth":
        u["recruit"] = 2
    if role == "Althea":
        u.update(attach=1, activate=1)
    if role == "Trait":
        u.update(kill=1, inspect=1)
    st.update({
        "Dokter": {"heal_min": 2}, "Penyihir": {"potions": {"poison": 0, "cure": 0}}, "Penghasut": {"stored": 0},
        "Greed": {"bonus": 0}, "Awakening": {"inherit": {}}, "Impostor": {"kills": 0},
        "Warga Desa Pria": {"regen": 1}, "Vampir": {"drain_kills": 0}, "Trait": {"kills": 0},
    }.get(role, {}))
    return st


class Match:
    def __init__(self, players: list[P], seed: int):
        self.players = players
        self.seed = seed
        self.rng = random.Random(seed)
        self.night_no = 1
        self.day = 1
        self.phase = "night"
        self.events: list[dict] = []
        self.curses: dict[int, dict] = {}        # target -> {by, amt, since}
        self.intents: dict[int, dict[str, dict]] = {}
        self.instant: dict[tuple[int, str], str] = {}   # hasil instan malam ini
        self.notes: dict[int, list[dict]] = {p.seat: [] for p in players}
        self.knowledge: dict[int, dict[int, str]] = {p.seat: {} for p in players}   # seat -> {target: role yang diketahui}
        self.spy_known: set[int] = set()          # seat tim jahat yang sudah tahu identitas Mata-mata
        self.sorc_pending_spy = False             # ramalan malam 1 yang menemukan Mata-mata
        self.sorc_night1: list[str] = []          # hasil ramalan malam 1 (dibagikan pagi hari)
        self.evil_known = False                   # tim jahat saling kenal (mulai pagi setelah malam 1)
        self.evil_mates: dict[int, set[int]] = {}  # roster rekan tiap anggota Tim Jahat, dibekukan saat saling kenal
        self.revive_choice: list[int] = []
        self.soul_info: list[int] = []
        self.winner: dict | None = None
        self.penipu_win: int | None = None
        self.vote = None                          # Vote (day.py) saat sesi voting berjalan
        self.last_vote: dict | None = None
        self.morning_queue: list[str] = []        # pengumuman kematian pasca-voting (diumumkan pagi berikutnya)
        self._eid = 0
        self._nid = 0
        self.now = lambda: 0.0                    # diganti Room dengan jam sebenarnya

    # ---- akses dasar -------------------------------------------------
    def p(self, seat: int) -> P:
        return self.players[seat - 1]

    def alive(self) -> list[P]:
        return [x for x in self.players if x.alive]

    def seats(self, pred) -> list[int]:
        return [x.seat for x in self.players if pred(x)]

    # ---- log & catatan -----------------------------------------------
    def log(self, text: str, kind: str = "public", seats: list[int] | None = None) -> None:
        self._eid += 1
        self.events.append({"id": self._eid, "day": self.day, "phase": self.phase, "kind": kind,
                            "text": text, "seats": seats, "ts": self.now()})

    def note(self, seat: int, text: str, kind: str = "info") -> None:
        self._nid += 1
        self.notes[seat].append({"id": self._nid, "text": text, "kind": kind, "ts": self.now(), "day": self.day})

    # ---- tim / klasifikasi -------------------------------------------
    def team(self, x: P) -> str:
        """Tim efektif (Althea mengikuti host; Myth/Legend = 'myth')."""
        if x.role == "Althea" and x.st.get("host"):
            return self.team(self.p(x.st["host"]))
        if x.role in ("Myth", "Legend"):
            return "myth"
        return x.faction

    def nclass(self, x: P) -> str | None:
        if x.faction != NEUTRAL:
            return None
        r = x.role
        if r in ("Vampir", "Myth", "Legend", "Cassel"):
            return "disruptor"
        if r == "Penipu":
            return "active"
        if r == "Survivor":
            return "passive"
        if r == "Trait":
            return "disruptor" if x.st.get("kills", 0) > 0 else "active"
        if r == "Althea":
            return "passive" if x.st.get("host") else "disruptor"
        return None

    # ---- kematian ----------------------------------------------------
    def kill(self, seat: int, causes: list[str], hide_role: bool = False) -> list[int]:
        """Matikan pemain beserta efek berantai. Mengembalikan seluruh seat yang baru mati."""
        x = self.p(seat)
        if not x.alive:
            return []
        dead = [seat]
        x.alive, x.hp = False, 0
        x.revealed = not hide_role
        x.st["death_causes"] = list(dict.fromkeys(causes))
        if hide_role:
            x.st["hide_role"] = True
        # Althea yang menempel pada host ini ikut mati; buff host hilang.
        if x.role == "Althea" and x.st.get("host"):
            h = self.p(x.st["host"])
            h.st.pop("althea", None)
        for a in self.players:
            if a.alive and a.role == "Althea" and a.st.get("host") == seat:
                dead += self.kill(a.seat, [f"kematian host {seat}"])
        # Bayangan yang menempel pada pemain ini (belum berpindah) ikut mati.
        for b in self.players:
            if b.alive and b.role == "Bayangan" and b.st.get("shadow_host") == seat and not b.st.get("transferred"):
                dead += self.kill(b.seat, [f"target menempel ({seat}) mati"])
        # Myth mati -> seluruh Legend mati.
        if x.role == "Myth":
            for g in self.players:
                if g.alive and g.role == "Legend":
                    dead += self.kill(g.seat, ["Myth gugur"])
        # Warisan Awakening dari pemain Tim Baik.
        if x.faction == GOOD:
            for aw in self.players:
                if aw.alive and aw.role == "Awakening" and aw.seat != seat:
                    inherit_from(self, aw, x)
        # Survivor mengetahui role asli setiap pemain yang mati.
        for s in self.players:
            if s.alive and s.role == "Survivor":
                self.knowledge[s.seat][seat] = x.role
                self.note(s.seat, f"Saksi: pemain {seat} ({x.name}) sebenarnya adalah {x.role}.", "result")
        return dead


INHERITABLE = {
    "Warga Desa Pria": ["detect"], "Warga Desa Wanita": ["override"], "Penjaga": ["protect"],
    "Penerawang": ["divine"], "Penyihir": ["potion_once"], "Pemburu": ["shoot"], "Dokter": ["heal"],
    "Mata-mata": ["visit"], "Victim": ["sacrifice"], "Hakim": ["trial"], "Dream Maker": ["dream"],
    "Soulweaver": ["revive"],
}


def inherit_from(m: Match, aw: P, dead: P) -> None:
    got = []
    for ab in INHERITABLE.get(dead.role, []):
        aw.st["inherit"][ab] = aw.st["inherit"].get(ab, 0) + 1
        got.append(ab)
    if dead.role == "Warga Desa Pria":
        aw.st["regen"] = max(aw.st.get("regen", 0), dead.st.get("regen", 1))
        got.append("regenerasi")
    if dead.role == "Thorn":
        aw.st["thorn"] = max(aw.st.get("thorn", 0), 2 if dead.st.get("thorn_x2") else 1)
        got.append("duri pantul")
    if got:
        m.note(aw.seat, f"Warisan dari {dead.role} (pemain {dead.seat}): {', '.join(got)}.", "result")


# ---------------------------------------------------------------- kemenangan
HEADLINES = {
    "good": "Tim Baik Menang!", "evil": "Tim Jahat Menang!", "penipu": "Penipu Menang!", "vampir": "Vampir Menang!",
    "cassel": "Cassel Menang!", "vampir_cassel": "Vampir & Cassel Menang!", "myth": "Myth & Legend Menang!",
    "draw": "Permainan Berakhir Seri",
}


def _members(m: Match, team: str) -> set[int]:
    return {x.seat for x in m.players if x.faction == team and x.role not in ("Legend", "Myth", "Althea")}


def _result(m: Match, key: str, base: set[int], reason: str) -> dict:
    if key == "draw":
        return {"key": key, "headline": HEADLINES[key], "reason": reason, "winners": []}
    win = set(base)
    for x in m.players:  # penumpang: Survivor hidup, Althea dengan host menang, Trait ikut Tim Baik
        if x.role == "Survivor" and x.alive:
            win.add(x.seat)
        if x.role == "Althea" and x.st.get("host") in base:
            win.add(x.seat)
        if x.role == "Trait" and key == "good" and x.st.get("kills", 0) == 0 and not x.st.get("voted_out"):
            win.add(x.seat)
    return {"key": key, "headline": HEADLINES[key], "reason": reason, "winners": sorted(win)}


def evaluate_win(m: Match) -> dict | None:
    """Urutan prioritas: Penipu; Vampir+Cassel; Myth; Tim Jahat; Tim Baik; (Survivor/Trait = penumpang)."""
    al = m.alive()
    if m.penipu_win is not None:
        return _result(m, "penipu", {m.penipu_win}, "Penipu berhasil disingkirkan lewat voting.")
    keys, base = [], set()
    for x in al:
        if x.role == "Vampir" and x.st.get("drain_kills", 0) >= 2:
            keys.append("vampir"); base.add(x.seat)
        if x.role == "Cassel" and x.hp >= 30:
            keys.append("cassel"); base.add(x.seat)
    if keys:
        key = "vampir_cassel" if len(keys) == 2 else keys[0]
        why = {"vampir": "Vampir membunuh dua pemain dengan drain.", "cassel": "HP Cassel mencapai 3,0.",
               "vampir_cassel": "Vampir dan Cassel sama-sama memenuhi syarat kemenangannya."}[key]
        return _result(m, key, base, why)
    disrupt = [x for x in al if m.nclass(x) == "disruptor"]
    good_alive = [x for x in al if x.faction == GOOD]
    evil_alive = [x for x in al if x.faction == EVIL]
    active = [x for x in al if m.nclass(x) == "active"]
    others = [x for x in al if x.role not in ("Myth", "Legend") and (
        x.faction in (GOOD, EVIL) or m.nclass(x) in ("disruptor", "active"))]
    myth_alive = any(x.role == "Myth" for x in al)
    legend_alive = any(x.role == "Legend" for x in al)
    if myth_alive and legend_alive and not others:
        team = {x.seat for x in m.players if x.role in ("Myth", "Legend")}
        return _result(m, "myth", team, "Myth dan Legend menyingkirkan semua lawan.")
    if evil_alive and not disrupt and len(good_alive) + len(active) <= len(evil_alive):
        return _result(m, "evil", _members(m, EVIL), "Jumlah Tim Jahat menyamai atau melebihi Tim Baik.")
    if good_alive and not evil_alive and not disrupt:
        return _result(m, "good", _members(m, GOOD), "Seluruh Tim Jahat dan netral pengganggu telah tersingkir.")
    if not any(x.faction in (GOOD, EVIL) or m.nclass(x) in ("disruptor", "active") for x in al):
        return _result(m, "draw", set(), "Tidak ada pihak yang masih mampu memenuhi syarat kemenangan.")
    return None

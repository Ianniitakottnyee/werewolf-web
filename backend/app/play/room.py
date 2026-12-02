"""Ruang permainan: lobi, penempatan pemain/bot, mesin fase, jadwal bot, chat."""
from __future__ import annotations

import logging
import random
import secrets
import time
from dataclasses import dataclass

from ..roles import ROLE_BY_NAME, ROLES
from . import bots, day, messages
from .abilities import night_slots, soul_slot, submit_night
from .core import ALL_NEUTRAL_START, EVIL, Match, P, evaluate_win, init_status, t
from .night import morning, preview_deaths, resolve_night

N_PLAYERS = 11
PRESETS = {"cepat": (30, 60, 30), "normal": (45, 120, 45), "santai": (75, 240, 75)}
AVATARS = ["🐺", "🦊", "🐱", "🐶", "🐼", "🐸", "🐵", "🦁", "🐯", "🐨", "🐰", "🐻", "🦉", "🐧", "🦄", "🐙", "🦇", "🐲", "🦝", "🐹"]
PHASE_LABEL = {"intro": "Pembagian Peran", "night": "Aksi Di Malam Hari", "morning": "Pagi Hari", "discussion": "Waktu Diskusi", "voting": "Voting",
               "vote_review": "Hasil Sementara", "vote_result": "Hasil Voting", "post_vote": "Pasca Voting", "finished": "Permainan Selesai"}
CHAT_PHASES = ("morning", "discussion", "voting", "vote_review", "vote_result", "post_vote")
SOUL_WINDOW = 8     # detik tetap tiap malam (agar ada/tidaknya Soulweaver tidak bocor lewat durasi)
POST_VOTE = 10      # detik tetap tiap hari (agar ada/tidaknya Impostor tidak bocor lewat durasi)
INTRO_SECONDS = 10  # layar pembagian peran sebelum malam 1 (waktu malam tidak terpotong)
CARD_CHANCE = 0.9   # kartu peran di lobi: peluang mendapat peran yang dipilih
MANDATORY_ROLES = {"Penerawang", "Sorcerer"}
DEALABLE = [r.name for r in ROLES if r.name != "Legend"]      # Legend hanya didapat lewat rekrutmen Myth
log = logging.getLogger("werewolf.play")


def as_int(v, label: str = "Nilai") -> int:
    """Bilangan bulat dari input klien; menolak bool, desimal, daftar, dsb. dengan RoomError (bukan TypeError)."""
    if isinstance(v, bool):
        raise RoomError(f"{label} tidak valid.")
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().lstrip("-").isdigit() and len(v.strip()) < 12:
        return int(v)
    raise RoomError(f"{label} tidak valid.")


def as_list(v, label: str = "Daftar") -> list:
    if v is None or v == "" or v is False:
        return []
    if not isinstance(v, (list, tuple)):
        raise RoomError(f"{label} tidak valid.")
    return list(v)


class RoomError(Exception):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


@dataclass
class Seat:
    kind: str = "empty"            # empty | human | bot
    name: str | None = None
    avatar: str | None = None
    token: str | None = None
    seen: float = 0.0
    client: str | None = None      # id perangkat (localStorage) untuk riwayat pertandingan; bukan akun
    card: str | None = None        # kartu peran pilihan pemain (rahasia; hanya terlihat oleh pemiliknya)


def clean_name(name: str | None) -> str:
    return " ".join((name or "").split())[:16] or "Pemain"


class Room:
    def __init__(self, code: str, clock=time.time, seed: int | None = None):
        self.code, self.clock = code, clock
        self.rng = random.Random(seed)
        self.seats = [Seat() for _ in range(N_PLAYERS)]
        self.host: int | None = None
        self.status, self.preset = "lobby", "normal"
        self.version = 1
        self.m: Match | None = None
        self.phase, self.phase_id, self.ends, self.total, self.sub = "lobby", 0, None, None, ""
        self.sched: list = []
        self.chat: list[dict] = []
        self._cid = 0
        self.last_say: dict[int, float] = {}
        self.soul_choices: dict[int, list[int]] = {}
        self.soul_dead: list[int] = []
        self.pending_bots: set[int] = set()
        self.vote_round = 1
        self.imp_done, self.imp_target = False, None
        self.last_result: dict | None = None
        self.night_started = 0.0
        self.quiet, self.last_alive = 0, N_PLAYERS
        self.touched = clock()
        self.game_no = 0
        self.result_snapshot: dict | None = None     # ResultView tanpa `my_result` (dipertahankan sampai game berikutnya)
        self.result_tokens: set[str] = set()         # token pemain yang ikut game terakhir
        self.imp_skipped = False
        self.on_finish = None                        # callback(room) saat game selesai (Manager menyimpan riwayat ke database)
        self.started_at: float | None = None

    # ------------------------------------------------------------------ util
    def bump(self) -> None:
        self.version += 1
        self.touched = self.clock()

    def timers(self) -> dict:
        n, d, v = PRESETS[self.preset]
        return {"night": n, "discussion": d, "voting": v}

    def seat_of(self, token: str | None) -> int | None:
        if token:
            for i, s in enumerate(self.seats):
                if s.kind == "human" and s.token == token:
                    return i + 1
        return None

    def humans(self) -> list[int]:
        return [i + 1 for i, s in enumerate(self.seats) if s.kind == "human"]

    def _later(self, delay: float, fn) -> None:
        self.sched.append((self.clock() + delay, self.phase_id, fn))

    def _new_phase(self, phase: str, seconds: float | None) -> None:
        self.phase, self.phase_id = phase, self.phase_id + 1
        self.ends = self.clock() + seconds if seconds else None
        self.total = seconds
        self.sched = []
        if self.m:
            self.m.phase = phase
        self.bump()

    # ------------------------------------------------------------------ lobi
    def join(self, name: str, avatar: str | None, token: str | None = None, client: str | None = None) -> tuple[int, str]:
        seat = self.seat_of(token)
        if seat:
            s = self.seats[seat - 1]
            if self.status == "lobby":
                s.name, s.avatar = clean_name(name), avatar or s.avatar
            if client:
                s.client = client
            s.seen = self.clock()
            self.bump()
            return seat, s.token
        if self.status != "lobby":
            raise RoomError("Permainan sudah berjalan. Tunggu ronde berikutnya.", 409)
        free = next((i for i, s in enumerate(self.seats) if s.kind == "empty"), None)
        if free is None:
            free = next((i for i, s in enumerate(self.seats) if s.kind == "bot"), None)
        if free is None:
            raise RoomError("Ruang sudah penuh.", 409)
        tok = secrets.token_urlsafe(12)
        self.seats[free] = Seat("human", clean_name(name), avatar if avatar in AVATARS else self.rng.choice(AVATARS), tok, self.clock(), client)
        if self.host is None:
            self.host = free + 1
        self.bump()
        return free + 1, tok

    def _need_host(self, seat: int) -> None:
        if seat != self.host:
            raise RoomError("Hanya host yang bisa melakukan ini.", 403)

    def _need_lobby(self) -> None:
        if self.status != "lobby":
            raise RoomError("Hanya bisa dilakukan saat di lobby.")

    def start_blockers(self) -> list[str]:
        out = []
        n = sum(1 for s in self.seats if s.kind != "empty")
        if n < N_PLAYERS:
            out.append(f"Slot belum penuh ({n}/{N_PLAYERS}). Undang teman atau isi sisa slot dengan bot.")
        if not self.humans():
            out.append("Minimal satu pemain manusia.")
        return out

    def fill_bots(self) -> None:
        names = [s.name for s in self.seats if s.name]
        pool = [n for n in bots.BOT_NAMES if f"Bot {n}" not in names]
        self.rng.shuffle(pool)
        for i, s in enumerate(self.seats):
            if s.kind == "empty":
                self.seats[i] = Seat("bot", f"Bot {pool.pop() if pool else i + 1}", self.rng.choice(AVATARS))
        self.bump()

    def clear_bots(self) -> None:
        self.seats = [Seat() if s.kind == "bot" else s for s in self.seats]
        self.bump()

    def leave(self, seat: int) -> None:
        s = self.seats[seat - 1]
        if self.status == "playing":
            self.seats[seat - 1] = Seat("bot", s.name, s.avatar)
            if self.m:
                self.m.p(seat).is_bot = True
        else:
            self.seats[seat - 1] = Seat()
        if self.host == seat:
            hs = self.humans()
            self.host = hs[0] if hs else None
        self.bump()

    def alive_room(self) -> bool:
        return bool(self.humans()) or self.clock() - self.touched < 600

    # ------------------------------------------------------------------ mulai game
    def start(self) -> None:
        blockers = self.start_blockers()
        if blockers:
            raise RoomError(blockers[0])
        seed = self.rng.randrange(2 ** 32)
        rr = random.Random(seed)
        roles = self._deal(rr)
        players = []
        for i, role in enumerate(roles, 1):
            r, s = ROLE_BY_NAME[role], self.seats[i - 1]
            players.append(P(i, s.name, s.avatar, s.kind == "bot", role, role, r.faction, t(r.hp),
                             t(r.max_hp if r.max_hp is not None else r.hp), r.votes, st=init_status(role)))
        self.m = Match(players, seed)
        self.m.now = self.clock
        self.game_no += 1
        self.status = "playing"
        self.started_at = self.clock()
        self.quiet, self.last_alive = 0, N_PLAYERS
        self.chat, self.last_result = [], None
        self.m.log("Permainan dimulai. Selamat bermain!", "system")
        self.m.tl("Permainan dimulai. Peran: " + ", ".join(f"{x.name} = {x.role}" for x in players) + ".", "sys")
        for tr, sv in self.m.acquainted:
            self.m.tl(f"{self.m.lab(tr)} dan {self.m.lab(sv)} saling mengenal sejak awal permainan.", "info", [tr, sv])
        self._new_phase("intro", INTRO_SECONDS)       # layar pembagian peran; malam 1 dimulai setelahnya

    def _deal(self, rr: random.Random) -> list[str]:
        """Komposisi 11 peran (Penerawang + 5 Tim Baik, Sorcerer + 2 Tim Jahat, 2 netral), lalu pembagian ke kursi.
        Pemain yang memakai kartu peran mendapat peran pilihannya dengan peluang CARD_CHANCE; bila perannya tidak ada di komposisi,
        satu peran lain di faksi yang sama (bukan Penerawang/Sorcerer dan bukan hasil kartu pemain lain) diganti olehnya."""
        by = lambda f, ex: [r.name for r in ROLES if r.faction == f and r.name != ex]
        roles = ["Penerawang"] + rr.sample(by("good", "Penerawang"), 5) + ["Sorcerer"] + rr.sample(by("evil", "Sorcerer"), 2) \
            + rr.sample(ALL_NEUTRAL_START, 2)
        wants = [(i, s.card) for i, s in enumerate(self.seats) if s.kind == "human" and s.card in DEALABLE]
        if not wants:
            rr.shuffle(roles)
            return roles
        rr.shuffle(wants)
        given: dict[int, str] = {}
        for i, role in wants:
            if role in given.values() or rr.random() >= CARD_CHANCE:
                continue
            if role not in roles:
                fac = ROLE_BY_NAME[role].faction
                swappable = [k for k, r in enumerate(roles)
                             if ROLE_BY_NAME[r].faction == fac and r not in MANDATORY_ROLES and r not in given.values()]
                if not swappable:
                    continue
                roles[rr.choice(swappable)] = role
            given[i] = role
        rest = list(roles)
        for r in given.values():
            rest.remove(r)
        rr.shuffle(rest)
        it = iter(rest)
        return [given[i] if i in given else next(it) for i in range(N_PLAYERS)]

    def set_card(self, seat: int, role) -> None:
        """Kartu peran: hanya di lobi, privat, pemakaian tak terbatas (tahap pengembangan)."""
        self._need_lobby()
        s = self.seats[seat - 1]
        if role in (None, "", False):
            s.card = None
        elif isinstance(role, str) and role in DEALABLE:
            s.card = role
        else:
            raise RoomError("Peran ini tidak bisa dipilih untuk kartu peran.")
        self.bump()

    # ------------------------------------------------------------------ malam
    def begin_night(self) -> None:
        m = self.m
        m.phase = "night"
        m.intents, m.instant, m.vote = {}, {}, None
        self.soul_choices, self.soul_dead, self.sub = {}, [], "collect"
        for x in m.players:
            x.st.pop("detect_list", None)
            x.st.pop("detect_actions", None)
        tm = self.timers()["night"]
        self._new_phase("night", tm)
        self.night_started = self.clock()
        m.log(f"Malam ke-{m.night_no} tiba. Para pemain beraksi dalam gelap...", "system")
        self.pending_bots = {x.seat for x in m.players if x.is_bot and (x.alive or x.role == "Ghost")}
        for seat in self.pending_bots:
            d = self.rng.uniform(1.5, max(2.5, tm * 0.5))
            self._later(d, lambda s=seat: self._bot_night(s))
            self._later(d + 1.2, lambda s=seat: self._bot_night(s, final=True))

    def _bot_night(self, seat: int, final: bool = False) -> None:
        m, x = self.m, self.m.p(seat)
        for sid, pay in bots.night_choices(m, x, self.rng):
            if sid in m.intents.get(seat, {}):
                continue
            try:
                submit_night(m, x, sid, pay)
            except ValueError:
                m.intents.setdefault(seat, {})[sid] = {"skip": True}
        if final:
            self.pending_bots.discard(seat)
        self.bump()

    def open_slots(self, seat: int) -> list[dict]:
        m, x = self.m, self.m.p(seat)
        return [s for s in night_slots(m, x) if s["id"] not in m.intents.get(seat, {})]

    def _night_done(self) -> bool:
        if self.pending_bots or self.clock() - self.night_started < 4:
            return False
        return all(not self.open_slots(h) for h in self.humans() if self.m.p(h).alive or self.m.p(h).role == "Ghost")

    def _finish_collect(self) -> None:
        m = self.m
        died = preview_deaths(m)
        dead_all = sorted(set(m.seats(lambda x: not x.alive)) | set(died))
        for x in m.alive():
            if x.role == "Soulweaver" or (x.role == "Awakening" and x.st["inherit"].get("revive", 0) > 0):
                m.note(x.seat, "Soulweaver: malam ini akan gugur → " + (", ".join(map(str, died)) or "tidak ada") + ".", "result")
        self.sub, self.soul_dead, self.soul_choices = "soul", dead_all, {}
        self._new_phase("night", SOUL_WINDOW)
        for x in m.alive():
            if x.is_bot and soul_slot(m, x, dead_all):
                self._later(self.rng.uniform(1, 3), lambda s=x.seat: self._bot_soul(s))

    def _bot_soul(self, seat: int) -> None:
        pay = bots.soul_choice(self.m, self.m.p(seat), self.soul_dead, self.rng)
        self.soul_choices[seat] = pay["targets"] if pay else []
        self.bump()

    def submit_soul(self, seat: int, targets: list[int], skip: bool = False) -> None:
        x = self.m.p(seat)
        s = soul_slot(self.m, x, self.soul_dead)
        if self.sub != "soul" or not s:
            raise RoomError("Kebangkitan tidak tersedia.")
        targets = [] if skip else [int(v) for v in targets]
        if len(set(targets)) != len(targets) or len(targets) > s["max"] or any(v not in self.soul_dead for v in targets):
            raise RoomError("Target kebangkitan tidak valid.")
        self.soul_choices[seat] = targets
        self.bump()

    def _soul_done(self) -> bool:
        need = [x.seat for x in self.m.alive() if soul_slot(self.m, x, self.soul_dead)]
        return all(s in self.soul_choices for s in need)

    def _resolve_night(self) -> None:
        m = self.m
        rep = resolve_night(m, soul=self.soul_choices)
        m.phase = "morning"
        for line in m.morning_queue:
            m.log(line)
        m.morning_queue = []
        if rep["dream"]:
            m.log("Malam mimpi: semua kemampuan non-informasi malam ini dibatalkan.")
        for seat in rep["died"]:
            m.log(m.death_line(seat))
        if not rep["died"]:
            m.log("Malam berlalu tanpa ada yang gugur.")
        for seat in rep.get("revived", []):
            m.log(messages.revived_sentence(m.lab(seat, role=False)))
        morning(m)
        win = evaluate_win(m)
        if win:
            return self._finish(win)
        self._new_phase("morning", 6)
        m.log(f"Hari ke-{m.day} dimulai. {len(m.alive())} pemain masih hidup.", "system")

    # ------------------------------------------------------------------ siang
    def _start_discussion(self) -> None:
        m = self.m
        d = self.timers()["discussion"]
        self._new_phase("discussion", d)
        for x in m.alive():
            if x.is_bot:
                for _ in range(self.rng.randint(1, 3)):
                    self._later(self.rng.uniform(3, max(4, d - 8)), lambda s=x.seat: self._bot_say(s))

    def _bot_say(self, seat: int) -> None:
        x = self.m.p(seat)
        if x.alive:
            line = bots.chat_line(self.m, x, self.rng)
            if line:
                self._say(seat, line, "all")

    def _start_voting(self) -> None:
        m = self.m
        day.new_vote(m)
        self.vote_round = 1
        self._new_phase("voting", self.timers()["voting"])
        m.log("Waktunya voting! Pilih siapa yang akan dieliminasi.", "system")
        self._plan_votes()

    def _plan_votes(self) -> None:
        tm = self.timers()["voting"]
        for x in self.m.alive():
            if x.is_bot:
                self._later(self.rng.uniform(1.5, max(2.5, tm * 0.6)), lambda s=x.seat: self._bot_vote(s))

    def _bot_vote(self, seat: int) -> None:
        m, x = self.m, self.m.p(seat)
        if m.vote is None or m.vote.stage != "voting" or not x.alive or seat in m.vote.choices:
            return
        try:
            day.submit_vote(m, x, bots.vote_choice(m, x, self.rng))
        except ValueError:
            m.vote.choices[seat] = {"choice": "abstain", "target": None, "althea": False}
        self.bump()

    def _to_review(self) -> None:
        m = self.m
        day.fill_abstain(m)
        m.vote.stage = "review"
        self._new_phase("vote_review", 10)
        for x in m.alive():
            if x.is_bot:
                self._later(self.rng.uniform(1, 4), lambda s=x.seat: self._bot_special(s))

    def _bot_special(self, seat: int) -> None:
        m, x = self.m, self.m.p(seat)
        if m.vote is None or not x.alive:
            return
        for pid, pay in bots.special_choice(m, x, self.rng):
            try:
                day.special(m, x, pid, pay)
            except ValueError:
                pass
        self._after_special()

    def _after_special(self) -> None:
        m = self.m
        if m.vote and m.vote.cancelled and m.vote.stage != "result":
            return self._resolve_vote()          # Penghasut membatalkan: langsung ke hasil (tanpa eksekusi, tanpa voting ulang)
        if m.vote and m.vote.stage == "voting" and (self.phase == "vote_review" or m.vote.round_no != self.vote_round):
            self.vote_round = m.vote.round_no
            self._new_phase("voting", max(20, int(self.timers()["voting"] * 0.7)))
            self._plan_votes()
        else:
            self.bump()

    def _resolve_vote(self) -> None:
        m = self.m
        day.fill_abstain(m)
        res = day.resolve_vote(m, self.rng)
        m.vote.stage = "result"
        m.log(res["text"])
        win = evaluate_win(m)
        if win:
            return self._finish(win)
        self._new_phase("vote_result", 7)

    def _post_vote(self) -> None:
        m = self.m
        imp = next((x for x in m.alive() if x.role == "Impostor" and day.impostor_targets(m, x)), None)
        self.imp_done, self.imp_target, self.imp_skipped = False, None, False
        self._new_phase("post_vote", POST_VOTE)
        if imp is not None and imp.is_bot:
            self._later(self.rng.uniform(1.5, 5), lambda: self._bot_impostor(imp))

    def _bot_impostor(self, imp: P) -> None:
        """Pembunuhan Impostor opsional: bot boleh memilih untuk tidak membunuh. Tidak ada pilihan otomatis untuk manusia."""
        if self.imp_done or not imp.alive:
            return
        choice = bots.impostor_choice(self.m, imp, self.rng)
        if choice is not None:
            try:
                return self._do_impostor(choice)
            except ValueError:
                pass
        self.imp_skipped = True
        self.bump()

    def _do_impostor(self, target: int) -> None:
        m = self.m
        imp = next((x for x in m.alive() if x.role == "Impostor"), None)
        if imp is None or self.imp_done:
            return
        day.impostor_kill(m, imp, target)
        self.imp_done, self.imp_target, self.imp_skipped = True, target, False
        win = evaluate_win(m)
        if win:
            return self._finish(win)
        self.bump()

    def _end_day(self) -> None:
        n = len(self.m.alive())
        self.quiet = self.quiet + 1 if n == self.last_alive else 0
        self.last_alive = n
        if self.quiet >= 6:  # anti-buntu: 6 hari berturut-turut tanpa korban -> seri
            return self._finish({"key": "draw", "headline": "Permainan Berakhir Seri", "winners": [],
                                 "reason": "Enam hari berturut-turut tanpa korban: permainan buntu."})
        self.m.night_no += 1
        self.m.day += 1
        self.begin_night()

    def _finish(self, win: dict) -> None:
        m = self.m
        m.winner = win
        self.status = "finished"
        self._new_phase("finished", None)
        m.log(f"{win['headline']} {win['reason']}", "system")
        m.tl(f"{win['headline']} {win['reason']}", "sys")
        from . import views  # impor lambat: views mengimpor konstanta dari modul ini
        self.last_result = {"win": win, "days": m.day}
        self.result_snapshot = views.build_result(self)
        self.result_tokens = {s.token for s in self.seats if s.kind == "human" and s.token}
        if self.on_finish is not None:
            try:
                self.on_finish(self)                       # simpan riwayat pertandingan (kegagalan tidak boleh mengganggu permainan)
            except Exception:
                log.exception("gagal menyimpan riwayat pertandingan")

    # ------------------------------------------------------------------ tick
    def tick(self) -> None:
        now = self.clock()
        due = [s for s in self.sched if s[0] <= now]
        self.sched = [s for s in self.sched if s[0] > now]
        for _, pid, fn in due:
            if pid == self.phase_id:
                fn()
        if self.status != "playing":
            return
        m, ph = self.m, self.phase
        over = self.ends is not None and now >= self.ends
        if ph == "night":
            if self.sub == "collect" and (over or self._night_done()):
                self._finish_collect()
            elif self.sub == "soul" and over:
                self._resolve_night()
        elif ph == "intro" and over:
            self.begin_night()
        elif ph == "morning" and over:
            self._start_discussion()
        elif ph == "discussion" and over:
            self._start_voting()
        elif ph == "voting":
            if m.vote.round_no != self.vote_round:
                self._after_special()
            elif over or day.all_voted(m):
                self._to_review()
        elif ph == "vote_review" and over:
            self._resolve_vote()
        elif ph == "vote_result" and over:
            self._post_vote()
        elif ph == "post_vote" and over:
            self._end_day()

    def abort(self, reason: str) -> None:
        """Hentikan paksa permainan yang rusak (dipakai server bila ruang berulang kali error)."""
        if self.status == "playing" and self.m:
            self._finish({"key": "draw", "headline": "Permainan Dihentikan", "winners": [], "reason": reason})

    # ------------------------------------------------------------------ chat
    def allowed_channels(self, seat: int) -> list[str]:
        if self.status == "finished":
            return ["all"]
        if self.status != "playing":
            return ["all"]
        x = self.m.p(seat)
        ch = []
        if not x.alive:
            ch.append("dead")
        elif self.phase in CHAT_PHASES:
            ch.append("all")
        if x.faction == EVIL and self.m.evil_known and self.phase == "night" and (x.alive or x.role == "Ghost"):
            ch.append("evil")
        elif x.alive and seat in self.m.spy_fake and self.m.evil_known and self.phase == "night":
            ch.append("evil")                       # Mata-mata penyusup (rekan palsu): boleh ikut obrolan Tim Jahat sebagai penyadap anonim
        return ch

    def _say(self, seat: int, text: str, channel: str) -> None:
        s = self.seats[seat - 1]
        self._cid += 1
        self.chat.append({"id": self._cid, "seat": seat, "name": s.name or "?", "avatar": s.avatar or "👤",
                          "channel": channel, "text": text, "ts": self.clock()})
        self.chat = self.chat[-300:]
        self.bump()

    def say(self, seat: int, text: str, channel: str) -> None:
        text = " ".join((text or "").split())[:200]
        if not text:
            raise RoomError("Pesan kosong.")
        if channel not in self.allowed_channels(seat):
            raise RoomError("Kamu tidak bisa mengirim pesan di kanal ini sekarang.", 403)
        now = self.clock()
        if now - self.last_say.get(seat, 0) < 0.6:
            raise RoomError("Terlalu cepat.", 429)
        self.last_say[seat] = now
        self._say(seat, text, channel)

    # ------------------------------------------------------------------ lobi: aksi tambahan
    def touch(self, seat: int | None) -> None:
        if seat:
            self.seats[seat - 1].seen = self.clock()

    def rename(self, seat: int, name: str, avatar: str | None = None) -> None:
        s = self.seats[seat - 1]
        if self.status == "playing":
            raise RoomError("Nama tidak bisa diubah saat permainan berjalan.")
        s.name = clean_name(name)
        if avatar in AVATARS:
            s.avatar = avatar
        self.bump()

    def kick(self, host: int, seat: int) -> None:
        self._need_host(host)
        self._need_lobby()
        if seat == host or not (1 <= seat <= N_PLAYERS) or self.seats[seat - 1].kind == "empty":
            raise RoomError("Slot tidak valid.")
        self.seats[seat - 1] = Seat()
        self.bump()

    def set_preset(self, host: int, key: str) -> None:
        self._need_host(host)
        self._need_lobby()
        if key not in PRESETS:
            raise RoomError("Pengaturan waktu tidak dikenal.")
        self.preset = key
        self.bump()

    def back_to_lobby(self) -> None:
        """Reset ruang ke lobi (bot dihapus, pemain manusia tetap). Hasil terakhir tetap tersimpan di `result_snapshot`."""
        if self.status == "lobby":
            return
        if self.status != "finished":
            raise RoomError("Permainan masih berjalan.")
        self.seats = [Seat() if s.kind == "bot" else s for s in self.seats]
        self.m, self.status, self.phase, self.ends, self.total, self.sub = None, "lobby", "lobby", None, None, ""
        self.sched, self.chat, self.pending_bots = [], [], set()
        self.phase_id += 1
        if self.host is None or self.seats[self.host - 1].kind != "human":
            hs = self.humans()
            self.host = hs[0] if hs else None
        self.bump()

    # ------------------------------------------------------------------ pintu masuk aksi pemain
    def act(self, token: str | None, body: dict) -> None:
        """Satu-satunya pintu aksi pemain. Melempar RoomError bila ditolak; server memvalidasi semuanya."""
        seat = self.seat_of(token)
        if seat is None:
            raise RoomError("Sesi tidak valid. Gabung ulang ke ruang ini.", 401)
        self.touch(seat)
        kind = body.get("type")
        if kind == "chat":
            return self.say(seat, str(body.get("text", "")), str(body.get("channel", "all")))
        if kind == "leave":
            return self.leave(seat)
        if kind == "back_to_lobby":
            return self.back_to_lobby()
        if kind == "rename":
            return self.rename(seat, str(body.get("name", "")), body.get("avatar"))
        if kind == "card":
            return self.set_card(seat, body.get("role"))
        if kind == "bots_fill":
            self._need_host(seat), self._need_lobby()
            return self.fill_bots()
        if kind == "bots_clear":
            self._need_host(seat), self._need_lobby()
            return self.clear_bots()
        if kind == "start":
            self._need_host(seat), self._need_lobby()
            return self.start()
        if kind == "kick":
            return self.kick(seat, as_int(body.get("seat", 0), "Slot"))
        if kind == "settings":
            return self.set_preset(seat, str(body.get("timer_preset", "")))
        if kind == "submit":
            return self.submit(seat, body)
        raise RoomError("Aksi tidak dikenal.")

    def submit(self, seat: int, body: dict) -> None:
        if self.status != "playing" or self.m is None:
            raise RoomError("Permainan tidak sedang berjalan.")
        m, x = self.m, self.m.p(seat)
        pid = str(body.get("prompt_id", ""))
        skip = bool(body.get("skip"))
        targets = [as_int(v, "Target") for v in as_list(body.get("targets"), "Target")]
        flags = [f for f in as_list(body.get("flags"), "Flag") if isinstance(f, str)]
        option = body.get("option")
        option = option if isinstance(option, str) or option is None else str(option)
        pay = {"option": option, "targets": targets, "flags": flags, "skip": skip}
        try:
            if self.phase == "night" and self.sub == "collect":
                submit_night(m, x, pid, pay)
            elif self.phase == "night" and self.sub == "soul":
                if not pid.startswith("revive"):
                    raise RoomError("Tidak ada aksi malam yang bisa dikirim sekarang.")
                self.submit_soul(seat, targets, skip)
            elif self.phase in ("voting", "vote_review") and pid == "vote":
                if self.phase != "voting" or m.vote is None:
                    raise RoomError("Voting sudah ditutup.")
                if skip:
                    pay.update(option="abstain", targets=[])
                day.submit_vote(m, x, pay)
            elif self.phase in ("voting", "vote_review") and pid.split("@")[0] in ("override", "trial", "cancel"):
                if skip:
                    raise RoomError("Tidak ada yang perlu dilewati.")
                day.special(m, x, pid, pay)
                self._after_special()
            elif pid == "detect_pick" and self.phase != "night":
                day.submit_info(m, x, pid, pay)
            elif pid == "impostor_kill" and self.phase == "post_vote":
                if x.role != "Impostor" or not x.alive or self.imp_done:
                    raise RoomError("Aksi ini tidak tersedia.")
                if skip:
                    self.imp_skipped = True                # opsional: boleh tidak membunuh siapa pun
                elif len(targets) != 1:
                    raise RoomError("Pilih satu korban, atau lewati.")
                else:
                    self._do_impostor(targets[0])
            else:
                raise RoomError("Aksi ini tidak tersedia pada fase sekarang.")
        except ValueError as e:
            self.bump()                                   # beberapa penolakan menambah pengetahuan pemain (mis. Mata-mata)
            raise RoomError(str(e))
        self.bump()

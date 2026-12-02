"""Lapisan tampilan: mengubah state ruang menjadi JSON PER PEMAIN (sesuai frontend/src/types.ts).

Aturan keamanan informasi — satu-satunya tempat state dibaca untuk dikirim ke klien:
  * role pemain lain hanya terlihat jika: sudah terungkap (mati/Impostor terungkap), rekan Tim Jahat (setelah saling kenal),
    pasangan Myth-Legend / Althea-host, hasil kemampuan informasi milik pemain itu sendiri, atau permainan sudah selesai;
  * HP pemain lain TIDAK dikirim (HP awal tiap role unik dan akan membocorkan role); hanya HP sendiri;
  * catatan privat, prompt aksi, dan kanal chat difilter per pemain.
"""
from __future__ import annotations

from ..roles import ROLE_BY_NAME
from . import catalog, day
from .abilities import MARK_ABS, night_slots, slot_status, soul_slot
from .core import EVIL, FACTION_LABEL, NEUTRAL, fl, shown_role
from .room import N_PLAYERS, PHASE_LABEL, PRESETS, Room

CONNECT_WINDOW = 30.0
NOTE_ID_OFFSET = 10_000_000


def _fmt(x: int) -> str:
    return str(fl(x)).replace(".", ",")


def _faction_of(role: str) -> str:
    return ROLE_BY_NAME[role].faction


# ------------------------------------------------------------------ lobi
def slots_view(room: Room) -> list[dict]:
    now = room.clock()
    out = []
    for i, s in enumerate(room.seats, 1):
        out.append({
            "seat": i, "kind": s.kind, "name": s.name, "avatar": s.avatar,
            "connected": True if s.kind == "bot" else (now - s.seen < CONNECT_WINDOW if s.kind == "human" else False),
            "is_host": room.host == i and s.kind == "human",
        })
    return out


def room_view(room: Room, token: str | None) -> dict:
    seat = room.seat_of(token)
    s = room.seats[seat - 1] if seat else None
    blockers = room.start_blockers() if room.status == "lobby" else []
    return {
        "version": room.version,
        "server_time": room.clock(),
        "code": room.code,
        "status": room.status,
        "me": {"seat": seat, "token_valid": seat is not None, "is_host": bool(seat and seat == room.host),
               "name": s.name if s else None, "avatar": s.avatar if s else None, "card": s.card if s else None},
        "host_seat": room.host,
        "slots": slots_view(room),
        "settings": {"timer_preset": room.preset, "timers": room.timers()},
        "can_start": room.status == "lobby" and not blockers,
        "start_blockers": blockers,
        "game": game_view(room, seat) if (room.status in ("playing", "finished") and seat and room.m) else None,
        "last_result": last_result_view(room, token, seat) if room.status == "lobby" else None,
    }


def last_result_view(room: Room, token: str | None, seat: int | None) -> dict | None:
    snap = room.result_snapshot
    if not snap or not token or token not in room.result_tokens:
        return None
    mine = snap["token_seats"].get(token)
    return _with_my_result(snap, mine)


# ------------------------------------------------------------------ pengetahuan role
def known_role(room: Room, viewer: int, target: int) -> str | None:
    """Role `target` yang BOLEH diketahui `viewer` (atau None)."""
    m = room.m
    x, v = m.p(target), m.p(viewer)
    if viewer == target or m.winner:
        return x.role
    if x.revealed:
        if x.st.get("cover_role") and m.knowledge[viewer].get(target) == x.role:
            return x.role                             # rekan Tim Jahat tetap melihat Bayangan yang berpindah sebagai Bayangan
        return shown_role(x)
    return m.knowledge[viewer].get(target)           # termasuk roster rekan Tim Jahat (dicatat saat saling kenal)


def _tags(room: Room, viewer: int, x) -> list[str]:
    m = room.m
    v = m.p(viewer)
    tags = []
    if not x.alive:
        tags.append("Gugur")
    elif x.revealed and x.seat != viewer:
        tags.append("Terungkap")
    if x.seat != viewer:
        if x.role == "Althea" and x.st.get("host") and m.knowledge[viewer].get(x.seat) == "Althea":
            tags.append("Althea")                      # Althea yang menempel padaku / pada timku
        elif x.seat in m.evil_mates.get(viewer, ()):
            tags.append("Rekan")
        if v.role == "Althea" and v.st.get("host") == x.seat:
            tags.append("Host")
        if v.role == "Bayangan" and v.st.get("shadow_host") == x.seat:
            tags.append("Target")
        if v.role in ("Myth", "Legend") and x.role == "Legend" and m.knowledge[viewer].get(x.seat) == "Legend":
            tags.append("Legend")                       # Myth dan sesama Legend saling mengenal (langsung saat rekrutmen selesai)
        if v.role == "Legend" and x.role == "Myth" and m.knowledge[viewer].get(x.seat) == "Myth":
            tags.append("Myth")
        if {v.role, x.role} == {"Trait", "Survivor"} and m.knowledge[viewer].get(x.seat) == x.role:
            tags.append("Saling kenal")                  # Trait dan Survivor saling mengetahui role sejak awal permainan
    return tags


# ------------------------------------------------------------------ pemain, voting
def _vote_totals(room: Room) -> dict[int, int] | None:
    m = room.m
    v = m.vote
    if v is None:
        return None
    if room.phase == "vote_review" and v.stage == "review":
        return day.tally(m)["totals"]
    if room.phase in ("vote_result", "post_vote") and m.last_vote is not None and v.stage == "result":
        return m.last_vote["totals"]
    return None


def players_view(room: Room, viewer: int) -> list[dict]:
    m = room.m
    totals = _vote_totals(room)
    out = []
    for x in m.players:
        role = known_role(room, viewer, x.seat)
        show_hp = x.seat == viewer or bool(m.winner)
        out.append({
            "seat": x.seat, "name": x.name, "avatar": x.avatar, "is_bot": x.is_bot, "is_me": x.seat == viewer,
            "alive": x.alive,
            "hp": fl(x.hp) if show_hp else None,
            "role": role,
            "role_faction": _faction_of(role) if role else None,
            "exposed": bool(x.role == "Impostor" and x.revealed and x.st.get("kills", 0) > 0),    # nama merah: Impostor yang sudah membunuh
            "tags": _tags(room, viewer, x),
            "vote_count": (totals.get(x.seat, 0) if totals is not None and x.alive else None),
        })
    return out


def voting_view(room: Room, viewer: int) -> dict | None:
    m = room.m
    v = m.vote
    if v is None or room.phase not in ("voting", "vote_review", "vote_result", "post_vote"):
        return None
    alive = len(m.alive())
    revealed = v.stage in ("review", "result")
    tl = None
    if revealed:
        tl = m.last_vote if v.stage == "result" and m.last_vote else day.tally(m)
    return {
        "stage": v.stage,
        "judge_candidates": list(v.candidates) if v.candidates is not None else None,
        "submitted_count": sum(1 for s in v.choices if m.p(s).alive),
        "alive_count": alive,
        "my_submitted": viewer in v.choices,
        "skips": tl["skips"] if tl else None,
        "abstains": tl["abstains"] if tl else None,
        # Siapa memilih siapa terbuka setelah waktu voting habis. Bobot per pemilih sengaja TIDAK dikirim
        # (bobot 2 / 0 / +1 membuka role Survivor, Trait, Myth, Althea); hanya total per target yang tampil.
        "votes": [{k: b[k] for k in ("voter", "choice", "target")} for b in tl["votes"]] if tl else None,
        "outcome": ({"eliminated": m.last_vote["eliminated"], "text": m.last_vote["text"]}
                    if v.stage == "result" and m.last_vote else None),
    }


# ------------------------------------------------------------------ prompt
def _finish_prompt(base: dict, status: dict, deadline) -> dict:
    return {**base, "required": base.get("required", False), "status": status["status"], "chosen": status["chosen"],
            "result": status["result"], "deadline": deadline}


def prompts_view(room: Room, viewer: int) -> list[dict]:
    m, x = room.m, room.m.p(viewer)
    if room.status != "playing":
        return []
    dl = room.ends
    out: list[dict] = []
    if room.phase == "night":
        if room.sub == "collect":
            for s in night_slots(m, x):
                out.append(_finish_prompt(s, slot_status(m, x, s), dl))
        elif room.sub == "soul":
            s = soul_slot(m, x, room.soul_dead)
            if s:
                if viewer in room.soul_choices:
                    st = {"status": "submitted", "chosen": {"option": None, "targets": room.soul_choices[viewer], "flags": []},
                          "result": None if room.soul_choices[viewer] else "Dilewati."}
                else:
                    st = {"status": "open", "chosen": None, "result": None}
                out.append(_finish_prompt(s, st, dl))
        return out
    if room.phase in ("voting", "vote_review") and m.vote is not None and x.alive:
        v = m.vote
        for p in day.vote_prompts(m, x):
            pid, base = p["id"], p
            c = v.choices.get(viewer) if pid == "vote" else None
            if pid == "vote" and day.vote_block_reason(m, x):
                st = {"status": "locked", "chosen": None, "result": day.vote_block_reason(m, x)}       # jatah vote 0: menu dinonaktifkan
            elif pid == "vote" and c is not None:
                st = {"status": "locked" if c["choice"] == "store" else "submitted",
                      "chosen": {"option": c["choice"], "targets": [c["target"]] if c["target"] else [],
                                 "flags": ["althea"] if c["althea"] else []}, "result": None}
            elif pid.split("@")[0] == "override" and v.override and v.override["by"] == viewer \
                    and (("@inh" in pid) == (v.override["src"] == "inh")):
                st = {"status": "submitted", "chosen": {"option": None, "targets": [v.override["target"]], "flags": []}, "result": None}
            else:
                st = {"status": "open", "chosen": None, "result": None}
            out.append(_finish_prompt(base, st, dl))
    if room.phase != "night" and x.alive:
        for p in day.info_prompts(m, x):
            out.append(_finish_prompt(p, {"status": "open", "chosen": None, "result": None}, None))
    if room.phase == "post_vote" and x.role == "Impostor" and x.alive:
        ts = day.impostor_targets(m, x)
        if ts or room.imp_done:
            p = {"id": "impostor_kill", "kind": "pick", "group": "post", "title": "Pembunuhan Impostor",
                 "desc": "Opsional: bunuh satu pemain sekarang, atau lewati. Kematian diumumkan besok pagi dan identitasmu terungkap.",
                 "targets": ts, "min": 1, "max": 1, "options": [], "flags": [], "required": False, "tap": True}
            if room.imp_done:
                st = {"status": "locked", "chosen": {"option": None, "targets": [room.imp_target] if room.imp_target else [], "flags": []},
                      "result": "Korban sudah dipilih."}
            elif room.imp_skipped:
                st = {"status": "submitted", "chosen": {"option": None, "targets": [], "flags": []}, "result": "Kamu memilih tidak membunuh."}
            else:
                st = {"status": "open", "chosen": None, "result": None}
            out.append(_finish_prompt(p, st, dl))
    return out


# ------------------------------------------------------------------ panel "aku"
def _chips(room: Room, p) -> list[dict]:
    m = room.m
    chips = []

    def add(label, tone="info"):
        chips.append({"label": label, "tone": tone})

    al = p.st.get("althea")
    if al and p.role == "Ghost":
        by_alive = room.m.p(al["by"]).alive
        if p.alive:
            if al.get("armed"):
                add("Buff Althea: bunuh diri → wujud arwah siap dipakai (1×)", "good")
            elif not al.get("activated"):
                add("Berkah Althea: kemampuan bunuh diri menunggu diaktifkan Althea", "info")
            if al.get("vote"):
                add("+1 vote tambahan siap dipakai", "good")
        add("Serangan arwahmu 0,6 magic damage (buff Althea)", "good")
        if not by_alive:
            add("Althea sudah gugur — buffnya tetap berlaku", "info")
    elif al:
        if al.get("armed"):
            add("Buff Althea aktif — siap dipakai", "good")
        elif al.get("active_kind") and not al.get("activated"):
            add("Berkah Althea: buff menunggu diaktifkan", "info")
        else:
            add("Berkah Althea aktif", "good")
        if al.get("vote"):
            add("+1 vote tambahan siap dipakai", "good")
    if p.role == "Penyihir":
        pt, bw = p.st["potions"], p.st["brew"]
        add(f"Stok ramuan: racun {pt['poison']}, obat {pt['cure']}")
        if bw["poison"] or bw["cure"]:
            add(f"Sedang diracik (siap malam depan): racun {bw['poison']}, obat {bw['cure']}", "info")
    if p.role == "Penghasut" and p.st.get("stored"):
        add(f"Damage tersimpan: {p.st['stored']}", "warn")
    if p.role == "Awakening":
        names = {"detect": "Deteksi", "override": "Override", "protect": "Perlindungan", "divine": "Penerawangan", "potion_once": "Ramuan",
                 "shoot": "Tembakan", "heal": "Perawatan", "visit": "Pengintaian", "sacrifice": "Pengorbanan", "trial": "Sidang",
                 "dream": "Malam Mimpi", "revive": "Kebangkitan"}
        inh = [f"{names.get(k, k)}×{n}" for k, n in p.st["inherit"].items() if n > 0]
        add("Skill warisan: " + (", ".join(inh) if inh else "belum ada"), "good" if inh else "info")
    if p.role == "Vampir":
        add(f"Drain membunuh: {p.st.get('drain_kills', 0)}/2", "warn")
    if p.role == "Cassel":
        add(f"HP {_fmt(p.hp)} / 3,0", "info")
        add("Pemulihan Massal: siap dipakai 1×" if p.st["uses"].get("mass_heal") else "Pemulihan Massal sudah terpakai",
            "good" if p.st["uses"].get("mass_heal") else "info")
    if p.role == "Dukun":
        cursed = sorted(t_ for t_, cu in room.m.curses.items() if cu["by"] == p.seat and room.m.p(t_).alive)
        if cursed:
            add("Kutukan aktif pada pemain " + ", ".join(map(str, cursed)), "warn")
    if p.role == "Trait" and p.st.get("kills"):
        add("Kamu sudah membunuh: kini netral pengganggu", "warn")
    if p.role == "Impostor" and p.revealed:
        add("Identitasmu sudah terungkap", "bad")
    if p.role == "Survivor" and p.st.get("immune"):
        add(f"Imunitas malam: lolos dari {p.st['immune']} kematian", "good")
    if p.role == "Bayangan" and p.st.get("shadow_host"):
        add(f"Menempel pada pemain {p.st['shadow_host']}", "info")
    if p.role == "Althea" and p.st.get("host"):
        add(f"Menempel pada pemain {p.st['host']}", "info")
    if p.role == "Legend" and p.st.get("old_armed"):
        add("Skill lama siap dipakai 1×", "good")
    if not p.alive:
        add("Kamu sudah gugur", "bad")
    return chips


def me_view(room: Room, seat: int) -> dict:
    m = room.m
    p = m.p(seat)
    card = catalog.card_by_name()[p.role]
    skills = []
    for s in card["skills"]:
        key = catalog.USES_KEY.get(s["name"])
        left = p.st["uses"].get(key) if key and key in p.st["uses"] else None
        skills.append({"name": s["name"], "kind": s["kind"], "text": s["text"], "uses_left": left})
    allies = []
    for x in m.players:
        if x.seat == seat:
            continue
        role = known_role(room, seat, x.seat)
        tags = _tags(room, seat, x)
        label = next((t for t in ("Althea", "Rekan", "Host", "Target", "Legend", "Myth", "Saling kenal") if t in tags), None)
        if label:
            names = {"Althea": "Althea yang menempel padamu" if x.st.get("host") == seat else "Althea (menempel pada timmu)", "Rekan": "Rekan Tim Jahat", "Host": "Host Althea-mu", "Target": "Target menempel",
                     "Legend": "Sesama Legend" if p.role == "Legend" else "Legend-mu", "Myth": "Myth-mu",
                     "Saling kenal": "Survivor (saling mengenal, tak bisa kamu bunuh)" if p.role == "Trait" else "Trait (saling mengenal, tak bisa membunuhmu)"}
            allies.append({"seat": x.seat, "role": role, "label": names[label]})
    notes = [{"id": n["id"], "text": n["text"], "kind": n["kind"] if n["kind"] in ("info", "warn", "result") else "info"}
             for n in m.notes[seat][-80:]]
    short = p.role.replace("Warga Desa ", "Warga ")
    return {
        "seat": seat, "role": p.role, "role_short": short, "faction": p.faction, "faction_label": FACTION_LABEL[p.faction],
        "alive": p.alive, "hp": fl(p.hp), "max_hp": fl(p.max_hp), "votes": day.weight(m, p), "brief": card["tagline"],
        "skills": skills, "allies": allies, "notes": notes, "chips": _chips(room, p),
    }


# ------------------------------------------------------------------ status, chat, log
def status_text(room: Room, viewer: int, prompts: list[dict]) -> str:
    m, x = room.m, room.m.p(viewer)
    ph = room.phase
    open_req = [p for p in prompts if p["status"] == "open"]
    if m.winner:
        return m.winner["headline"]
    if ph == "night":
        if room.sub == "soul":
            if any(p["id"].startswith("revive") and p["status"] == "open" for p in prompts):
                return "Pilih jiwa yang ingin dihidupkan kembali."
            return "Fajar hampir tiba..."
        if not x.alive and not prompts:
            return "Kamu sudah gugur. Menunggu pemain lain..."
        if open_req:
            return "Pilih aksi malammu sebelum waktu habis."
        return "Silakan menunggu tindakan pemain yang lain"
    if ph == "intro":
        return "Kenali perananmu. Malam pertama segera dimulai."
    if ph == "morning":
        return "Pagi tiba. Simak kabar semalam."
    if ph == "discussion":
        return "Waktunya berdiskusi. Siapa yang mencurigakan?" if x.alive else "Kamu gugur. Kamu bisa mengobrol di kanal Arwah."
    if ph == "voting":
        if not x.alive:
            return "Voting sedang berlangsung. Kamu sudah gugur."
        if m.vote and m.vote.candidates is not None:
            return "Sidang Hakim! Pilih salah satu kandidat."
        if m.vote and viewer in m.vote.choices:
            return "Pilihanmu terkirim. Kamu masih bisa mengubahnya sampai waktu habis."
        return "Pilih pemain yang akan dieliminasi (atau skip)."
    if ph == "vote_review":
        return "Suara dibuka. Menunggu hasil akhir..."
    if ph == "vote_result":
        return (m.last_vote or {}).get("text") or "Hasil voting."
    if ph == "post_vote":
        if any(p["id"] == "impostor_kill" and p["status"] == "open" for p in prompts):
            return "Mau membunuh seseorang? Kamu boleh melewatkannya."
        return "Menjelang malam..."
    return ""


def chat_view(room: Room, viewer: int) -> list[dict]:
    m, x = room.m, room.m.p(viewer)
    over = bool(m.winner)
    infiltrator = x.alive and viewer in m.spy_fake        # Mata-mata penyusup: membaca obrolan Tim Jahat tanpa tahu pengirimnya
    out = []
    for c in room.chat[-200:]:
        ch = c["channel"]
        row = {"id": c["id"], "seat": c["seat"], "name": c["name"], "avatar": c["avatar"], "channel": ch, "text": c["text"], "ts": c["ts"]}
        if over or ch == "all" or (ch == "dead" and not x.alive) or (ch == "evil" and x.faction == EVIL and x.orig_role != "Althea"):
            out.append(row)
        elif ch == "evil" and infiltrator:
            if c["seat"] != viewer:
                row.update(seat=0, name="Anonim", avatar="❔")
            out.append(row)
    return out[-150:]


def log_view(room: Room, viewer: int) -> list[dict]:
    m = room.m
    out = []
    for e in m.events[-200:]:
        if e["seats"] is None or viewer in e["seats"]:
            out.append({"id": e["id"], "day": e["day"], "phase": e["phase"], "ts": e["ts"],
                        "kind": e["kind"] if e["kind"] in ("public", "system", "team") else "public", "text": e["text"]})
    for n in m.notes[viewer][-80:]:
        out.append({"id": NOTE_ID_OFFSET + n["id"], "day": n["day"], "phase": "note", "ts": n["ts"], "kind": "private", "text": n["text"]})
    out.sort(key=lambda e: (e["ts"], e["id"]))
    return out[-200:]


# ------------------------------------------------------------------ game & hasil
def night_marks(room: Room, viewer: int) -> list[dict]:
    """Tanda penyerang di foto target, hanya untuk Tim Jahat (mulai malam 2, setelah saling kenal). Pengintaian Mata-mata penyusup
    sengaja tampil sama persis dengan serangan rekan."""
    m, x = room.m, room.m.p(viewer)
    if room.phase != "night" or room.sub != "collect" or x.faction != EVIL or not m.evil_known:
        return []
    roster = set(m.evil_mates.get(viewer, ())) | {viewer}
    out = []
    for seat, slots in sorted(m.intents.items()):
        if seat not in roster:
            continue
        for sid, it in slots.items():
            if sid.split("@")[0] in MARK_ABS and not it.get("skip"):
                out.extend({"from": seat, "to": t} for t in it.get("targets", []))
    return out


def game_view(room: Room, seat: int) -> dict:
    m = room.m
    prompts = prompts_view(room, seat)
    finished = room.status == "finished"
    return {
        "day": m.day, "night": m.night_no, "phase": room.phase, "phase_label": PHASE_LABEL.get(room.phase, room.phase),
        "phase_ends_at": room.ends, "phase_total": room.total,
        "status_text": status_text(room, seat, prompts),
        "team_bar": {"good": 6, "evil": 3, "neutral": 2},
        "players": players_view(room, seat),
        "me": me_view(room, seat),
        "prompts": prompts,
        "chat_channels": room.allowed_channels(seat),
        "chat": chat_view(room, seat),
        "log": log_view(room, seat),
        "voting": voting_view(room, seat),
        "night_marks": night_marks(room, seat),
        "actions": [{"id": a["id"], "stage": a["stage"], "kind": a["kind"], "text": a["text"]} for a in m.alog[seat][-250:]],
        "result": _with_my_result(room.result_snapshot, seat) if finished and room.result_snapshot else None,
    }


def build_result(room: Room) -> dict:
    """Snapshot hasil akhir (semua role terbuka). `my_result` ditambahkan per pemain lewat `_with_my_result`."""
    m, win = room.m, room.m.winner
    winners = set(win["winners"])
    players = [{"seat": x.seat, "name": x.name, "avatar": x.avatar, "role": x.role, "orig_role": x.orig_role,
                "faction": x.faction, "alive": x.alive, "won": x.seat in winners, "hp": fl(x.hp)} for x in m.players]
    timeline = [{"id": e["id"], "day": e["day"], "phase": e["phase"], "ts": e["ts"],
                 "kind": e["kind"] if e["kind"] in ("public", "system", "team") else "public", "text": e["text"]}
                for e in m.events if e["seats"] is None]
    chronicle = [{"id": e["id"], "stage": e["stage"], "kind": e["kind"], "text": e["text"], "seats": e["seats"]} for e in m.timeline]
    return {"game_no": room.game_no, "winner_key": win["key"], "headline": win["headline"], "reason": win["reason"],
            "winning_seats": sorted(winners), "players": players, "days": m.day, "timeline": timeline, "chronicle": chronicle,
            "token_seats": {s.token: i for i, s in enumerate(room.seats, 1) if s.kind == "human" and s.token}}


def _with_my_result(snap: dict | None, seat: int | None) -> dict | None:
    if snap is None:
        return None
    out = {k: v for k, v in snap.items() if k != "token_seats"}
    if snap["winner_key"] == "draw":
        out["my_result"] = "draw"
    else:
        out["my_result"] = "win" if seat in snap["winning_seats"] else "lose"
    return out

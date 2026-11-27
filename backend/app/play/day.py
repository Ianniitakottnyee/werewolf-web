"""Fase siang: voting (vote/skip/abstain/simpan), sidang Hakim, override, pembatalan Penghasut, Survivor, Impostor."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .core import EVIL, Match, P


@dataclass
class Vote:
    round_no: int = 1
    candidates: list[int] | None = None          # sidang Hakim
    choices: dict[int, dict] = field(default_factory=dict)   # seat -> {choice,target,althea}
    override: dict | None = None                 # {by, src, target}
    stage: str = "voting"
    stored: set = field(default_factory=set)     # Penghasut yang sudah menyimpan suara di sesi ini


def new_vote(m: Match) -> Vote:
    m.vote = Vote()
    return m.vote


def _opt(value, label, needs_target=False, desc=None):
    d = {"value": value, "label": label, "needs_target": needs_target}
    if desc:
        d["desc"] = desc
    return d


def day_uses(p: P, ab: str) -> list[str]:
    """Sumber pemakaian kemampuan siang: '' (milik sendiri) dan/atau 'inh' (warisan Awakening)."""
    out = []
    if p.st["uses"].get(ab, 0) > 0:
        out.append("")
    if p.role == "Awakening" and p.st["inherit"].get(ab, 0) > 0:
        out.append("inh")
    return out


def vote_prompts(m: Match, p: P) -> list[dict]:
    """Prompt voting untuk pemain hidup `p` sesuai tahap (voting / review)."""
    v = m.vote
    if v is None or not p.alive:
        return []
    out = []
    cand = v.candidates
    alive = [x.seat for x in m.alive()]
    tg = cand if cand is not None else alive
    if v.stage == "voting":
        if cand is not None:
            opts = [_opt("vote", "Pilih kandidat", True)] + ([_opt("abstain", "Tidak memilih")] if p.role == "Penghasut" else [])
        else:
            opts = [_opt("vote", "Vote", True), _opt("skip", "Skip"), _opt("abstain", "Tidak memilih")]
            if p.role == "Penghasut":
                if p.seat not in v.stored:
                    opts.append(_opt("store", "Simpan suara", desc="Jadi 1 physical damage tersimpan"))
        al = p.st.get("althea")
        flags = [{"key": "althea", "label": "Pakai vote tambahan Althea (+1)", "available": bool(al and al.get("vote"))}] if al else []
        out.append({"id": "vote", "kind": "vote", "group": "vote", "title": "Voting" if cand is None else "Sidang Hakim",
                    "desc": "Pilih pemain yang akan dieliminasi." if cand is None else "Semua pemain hidup wajib memilih salah satu kandidat.",
                    "targets": tg, "min": 0, "max": 1, "options": opts, "flags": flags, "required": cand is not None})
    # Override Warga Desa Wanita (juga warisan Awakening)
    for src in day_uses(p, "override"):
        out.append({"id": "override" + ("@inh" if src else ""), "kind": "pick", "group": "day", "title": "Override Voting",
                    "desc": "Tetapkan satu pemain sebagai target eliminasi mutlak (menggantikan hasil suara).",
                    "targets": [s for s in tg if s != p.seat], "min": 1, "max": 1, "options": [], "flags": [], "required": False})
    if v.stage == "review" and cand is None:
        for src in day_uses(p, "trial"):
            out.append({"id": "trial" + ("@inh" if src else ""), "kind": "pick", "group": "day", "title": "Sidang Khusus",
                        "desc": "Pilih 2–4 kandidat. Suara direset dan voting diulang hanya di antara kandidat.",
                        "targets": [s for s in alive if s != p.seat], "min": 2, "max": 4, "options": [], "flags": [], "required": False})
    if p.role == "Penghasut" and p.st["uses"].get("cancel", 0) > 0:
        out.append({"id": "cancel", "kind": "confirm", "group": "day", "title": "Batalkan Voting",
                    "desc": "Batalkan seluruh suara dan ulangi voting (sisa: %d)." % p.st["uses"]["cancel"],
                    "targets": [], "min": 0, "max": 0, "options": [], "flags": [], "required": False})
    return out


def submit_vote(m: Match, p: P, payload: dict) -> str:
    v = m.vote
    if v is None or v.stage != "voting" or not p.alive:
        raise ValueError("Voting tidak sedang berlangsung.")
    choice = payload.get("option") or "vote"
    targets = payload.get("targets") or []
    prev = v.choices.get(p.seat)
    if prev and prev["choice"] == "store":
        raise ValueError("Suara yang sudah disimpan tidak bisa diubah.")
    cand = v.candidates
    if cand is not None and choice not in (("vote", "abstain") if p.role == "Penghasut" else ("vote",)):
        raise ValueError("Pada sidang Hakim pilihan ini tidak diperbolehkan.")
    if choice not in ("vote", "skip", "abstain", "store"):
        raise ValueError("Pilihan voting tidak dikenal.")
    if choice == "store" and p.role != "Penghasut":
        raise ValueError("Hanya Penghasut yang bisa menyimpan suara.")
    target = None
    if choice == "vote":
        if len(targets) != 1 or targets[0] not in (cand if cand is not None else m.seats(lambda x: x.alive)):
            raise ValueError("Pilih satu pemain yang valid.")
        target = int(targets[0])
    use_althea = "althea" in (payload.get("flags") or [])
    if use_althea and not (choice == "vote" and p.st.get("althea", {}).get("vote")):
        raise ValueError("Vote tambahan Althea tidak tersedia.")
    if choice == "store":
        if p.seat in v.stored:
            raise ValueError("Kamu sudah menyimpan suara di sesi voting ini.")
        v.stored.add(p.seat)
        p.st["stored"] += 1
    v.choices[p.seat] = {"choice": choice, "target": target, "althea": use_althea}
    return "Pilihan terkirim."


def fill_abstain(m: Match) -> None:
    for x in m.alive():
        m.vote.choices.setdefault(x.seat, {"choice": "abstain", "target": None, "althea": False})


def all_voted(m: Match) -> bool:
    return all(x.seat in m.vote.choices for x in m.alive())


def _consume(p: P, ab: str, src: str) -> None:
    if src == "inh":
        p.st["inherit"][ab] -= 1
    else:
        p.st["uses"][ab] -= 1


def special(m: Match, p: P, pid: str, payload: dict) -> str:
    """override / trial / cancel."""
    v = m.vote
    ab, _, src = pid.partition("@")
    if v is None or v.stage not in ("voting", "review") or not p.alive:
        raise ValueError("Kemampuan ini hanya bisa dipakai saat voting.")
    if ab not in ("override", "trial", "cancel") or (ab == "cancel" and p.role != "Penghasut"):
        raise ValueError("Kemampuan tidak dikenal.")
    if ab != "cancel" and src not in day_uses(p, ab):
        raise ValueError("Kemampuan tidak tersedia atau sudah habis.")
    if ab == "cancel" and p.st["uses"].get("cancel", 0) <= 0:
        raise ValueError("Kesempatan membatalkan voting sudah habis.")
    tg = [int(x) for x in payload.get("targets") or []]
    if ab == "override":
        pool = v.candidates if v.candidates is not None else m.seats(lambda x: x.alive)
        if len(tg) != 1 or tg[0] not in pool or tg[0] == p.seat:
            raise ValueError("Target override tidak valid.")
        v.override = {"by": p.seat, "src": src, "target": tg[0]}
        return f"Override diset ke pemain {tg[0]}."
    if ab == "trial":
        if v.stage != "review" or v.candidates is not None:
            raise ValueError("Sidang hanya bisa dimulai setelah semua suara awal masuk.")
        alive = m.seats(lambda x: x.alive)
        if not (2 <= len(tg) <= 4) or len(set(tg)) != len(tg) or any(s not in alive or s == p.seat for s in tg):
            raise ValueError("Pilih 2–4 pemain lain yang masih hidup.")
        _consume(p, "trial", src)
        v.candidates, v.choices, v.override = tg, {}, None      # override batal tetapi tidak hangus
        v.stage, v.round_no = "voting", v.round_no + 1
        m.log(f"Hakim mengadakan sidang khusus! Kandidat: {', '.join(map(str, tg))}. Suara direset; semua wajib memilih.")
        return "Sidang dimulai."
    p.st["uses"]["cancel"] -= 1
    v.choices, v.override = {}, None
    v.stage, v.round_no = "voting", v.round_no + 1
    m.log("Voting dibatalkan! Seluruh suara dihapus dan voting diulang.")
    return "Voting dibatalkan."


def weight(m: Match, p: P) -> int:
    return p.votes + p.st.get("trait_vote", 0)


def tally(m: Match) -> dict:
    v = m.vote
    totals: dict[int, int] = {}
    skips = abst = 0
    detail = []
    for seat, c in sorted(v.choices.items()):
        x = m.p(seat)
        if not x.alive:
            continue
        w = weight(m, x) + (1 if c["althea"] and x.st.get("althea", {}).get("vote") else 0)
        if c["choice"] == "vote":
            totals[c["target"]] = totals.get(c["target"], 0) + w
        elif c["choice"] == "skip":
            skips += 1
        else:
            abst += 1
        detail.append({"voter": seat, "choice": c["choice"], "target": c["target"], "weight": w if c["choice"] == "vote" else 0})
    return {"totals": totals, "skips": skips, "abstains": abst, "votes": detail}


def resolve_vote(m: Match, rng: random.Random) -> dict:
    v = m.vote
    tl = tally(m)
    totals, skips = tl["totals"], tl["skips"]
    elim, note, tie, via_override = None, "", False, False
    if v.override and m.p(v.override["target"]).alive:
        elim, via_override = v.override["target"], True
        _consume(m.p(v.override["by"]), "override", v.override["src"])
    elif totals:
        top = max(totals.values())
        if top <= skips:
            note = "Hasil voting: skip. Tidak ada yang dieliminasi."
        else:
            leaders = sorted(s for s, n in totals.items() if n == top)
            if len(leaders) == 1:
                elim = leaders[0]
            else:
                tie, note = True, "Suara seri. Tidak ada yang dieliminasi."
                for s in leaders:
                    c = m.p(s)
                    if c.role == "Penipu" and c.st.get("althea"):
                        m.penipu_win = s
    else:
        note = "Tidak ada suara masuk. Tidak ada yang dieliminasi."
    for seat, c in v.choices.items():  # vote tambahan Althea dipakai hanya bila suara benar-benar dihitung
        if c["althea"] and c["choice"] == "vote" and m.p(seat).st.get("althea"):
            m.p(seat).st["althea"]["vote"] = False
    text = note
    if elim is not None:
        asked = elim
        s = m.p(elim)
        if s.role == "Survivor" and s.st["uses"].get("redirect", 0) > 0:
            pool = [x.seat for x in m.alive() if x.seat != elim]
            if pool:
                s.st["uses"]["redirect"] -= 1
                elim = rng.choice(pool)
                m.note(asked, f"Eliminasimu dialihkan ke pemain {elim}.", "result")
        victim = m.p(elim)
        if victim.role == "Trait":
            victim.st["voted_out"] = True
        if victim.role == "Penipu":
            m.penipu_win = elim
        m.kill(elim, ["voting"])
        head = "Override Warga Desa Wanita! " if via_override else ""
        suffix = "" if via_override else f" dengan {totals.get(asked, 0)} suara"
        text = f"{head}Pemain {elim} ({victim.name}) dieliminasi{suffix}. Rolenya: {victim.role}."
    res = {**tl, "eliminated": elim, "text": text, "tie": tie}
    m.last_vote = res
    return res


# ---------------------------------------------------------------- pasca-voting & info
def spy_shielded(m: Match, imp: P, seat: int) -> bool:
    """Mata-mata yang identitasnya belum terungkap bagi Impostor ini (belum boleh diserang)."""
    return m.p(seat).role == "Mata-mata" and imp.seat not in m.spy_known


def impostor_targets(m: Match, imp: P) -> list[int]:
    # Mata-mata yang belum terungkap tetap ada di daftar (agar tidak bisa dikenali dari "kursi yang hilang").
    return [x.seat for x in m.alive() if x.seat != imp.seat and x.faction != EVIL]


def impostor_kill(m: Match, imp: P, target: int) -> None:
    if target not in impostor_targets(m, imp):
        raise ValueError("Target Impostor tidak valid.")
    if spy_shielded(m, imp, target):
        m.knowledge[imp.seat][target] = "Mata-mata"
        raise ValueError("Impostor belum dapat menyerang Mata-mata yang identitasnya belum terungkap.")
    dead = m.kill(target, ["aksi Impostor"])
    imp.st["kills"] += 1
    if imp.st.pop("conceal", False):
        pass                                    # buff Althea: pembunuhan ini tidak mengungkap identitas
    else:
        imp.st["reveal_next"] = True
    for d in dead:
        x = m.p(d)
        m.morning_queue.append(f"Pemain {d} ({x.name}, {x.role}) gugur akibat aksi Impostor.")
        m.note(d, "Kamu dibunuh Impostor setelah voting.", "warn")


def info_prompts(m: Match, p: P) -> list[dict]:
    """Tindak lanjut Warga Desa Pria (pilih satu pemain aktif untuk diketahui aksinya)."""
    lst = p.st.get("detect_list")
    if p.alive and lst:
        return [{"id": "detect_pick", "kind": "pick", "group": "info", "title": "Deteksi Aktivitas",
                 "desc": "Pilih satu pemain aktif malam tadi untuk diketahui aksinya.", "targets": lst, "min": 1, "max": 1,
                 "options": [], "flags": [], "required": False}]
    return []


def submit_info(m: Match, p: P, pid: str, payload: dict) -> str:
    if pid != "detect_pick" or not p.st.get("detect_list"):
        raise ValueError("Tidak ada tindak lanjut yang tersedia.")
    tg = [int(x) for x in payload.get("targets") or []]
    if len(tg) != 1 or tg[0] not in p.st["detect_list"]:
        raise ValueError("Pilih satu pemain dari daftar aktif.")
    txt = f"Deteksi: pemain {tg[0]} {p.st['detect_actions'][tg[0]].split(' → ')[0]}" + (
        " → " + p.st["detect_actions"][tg[0]].split(" → ")[1] if " → " in p.st["detect_actions"][tg[0]] else "") + "."
    p.st.pop("detect_list", None)
    m.note(p.seat, txt, "result")
    return txt

"""Fase siang: voting (vote/skip/abstain/simpan), sidang Hakim, override, pembatalan Penghasut, Survivor, Impostor."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import messages
from .abilities import allies_of
from .core import EVIL, Match, P


@dataclass
class Vote:
    round_no: int = 1
    candidates: list[int] | None = None          # sidang Hakim
    choices: dict[int, dict] = field(default_factory=dict)   # seat -> {choice,target,althea}
    override: dict | None = None                 # {by, src, target}
    stage: str = "voting"
    stored: set = field(default_factory=set)     # Penghasut yang sudah menyimpan suara di sesi ini
    cancelled: bool = False                      # Penghasut membatalkan sesi: tidak ada eksekusi hari ini (voting tidak diulang)


def log_votes(m: Match, tl: dict) -> None:
    """Tulis ke lini masa siapa memilih siapa (dipanggil saat suara dihitung, direset oleh Hakim, atau dibatalkan Penghasut)."""
    L = m.lab
    for b in tl["votes"]:
        who = b["voter"]
        if b["choice"] == "vote":
            m.tl(f"{L(who)} memilih {L(b['target'])} (bobot suara {b['weight']}).", "vote", [who, b["target"]])
            m.mine(who, f"Kamu memilih {L(b['target'], role=False)}.", "vote")
        elif b["choice"] == "skip":
            m.tl(f"{L(who)} memilih skip.", "vote", [who])
            m.mine(who, "Kamu memilih skip.", "vote")
        elif b["choice"] == "store":
            m.tl(f"{L(who)} menyimpan suaranya sebagai damage tersimpan.", "vote", [who])
            m.mine(who, "Kamu menyimpan suaramu sebagai damage tersimpan.", "vote")
        elif vote_block_reason(m, m.p(who)):
            m.tl(f"{L(who)} tidak punya hak suara (jatah vote 0).", "vote", [who])
        else:
            m.tl(f"{L(who)} tidak memilih.", "vote", [who])
            m.mine(who, "Kamu tidak memilih.", "vote")
    top = ", ".join(f"{L(s, role=False)} = {n}" for s, n in sorted(tl["totals"].items(), key=lambda kv: -kv[1])) or "tidak ada"
    m.tl(f"Total suara: {top}; skip {tl['skips']}; tidak memilih {tl['abstains']}.", "vote")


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
        desc = "Pilih pemain yang akan dieliminasi." if cand is None else "Semua pemain hidup wajib memilih salah satu kandidat."
        if weight(m, p) < 1:                                  # jatah vote 0: hanya boleh memilih lewat vote tambahan Althea (bila ada)
            desc = ("Jatah votemu 0, jadi menu voting dinonaktifkan." if vote_block_reason(m, p) else
                    "Jatah votemu 0. Kamu hanya bisa memilih dengan vote tambahan Althea (centang opsinya).")
            opts = [o for o in opts if o["value"] == "vote"]
        out.append({"id": "vote", "kind": "vote", "group": "vote", "title": "Voting" if cand is None else "Sidang Hakim",
                    "desc": desc,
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
                    "desc": "Batalkan sesi voting hari ini. Tidak ada yang dieksekusi dan voting tidak diulang (sisa: %d)." % p.st["uses"]["cancel"],
                    "targets": [], "min": 0, "max": 0, "options": [], "flags": [], "required": False})
    return out


def submit_vote(m: Match, p: P, payload: dict) -> str:
    v = m.vote
    if v is None or v.stage != "voting" or not p.alive:
        raise ValueError("Voting tidak sedang berlangsung.")
    reason = vote_block_reason(m, p)
    if reason:
        raise ValueError(reason)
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
    if weight(m, p) < 1 and not (choice == "vote" and use_althea):          # jatah 0: skip/abstain/vote biasa tidak berarti apa-apa
        raise ValueError("Jatah votemu 0. Kamu hanya bisa memilih dengan vote tambahan Althea.")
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
    return all(x.seat in m.vote.choices or vote_block_reason(m, x) for x in m.alive())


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
        m.tl(f"{m.lab(p.seat)} memakai Override: menetapkan {m.lab(tg[0])} sebagai target eliminasi.", "act", [p.seat, tg[0]])
        m.mine(p.seat, f"Kamu memakai Override pada {m.lab(tg[0], role=False)}.")
        return f"Override diset ke pemain {tg[0]}."
    if ab == "trial":
        if v.stage != "review" or v.candidates is not None:
            raise ValueError("Sidang hanya bisa dimulai setelah semua suara awal masuk.")
        alive = m.seats(lambda x: x.alive)
        if not (2 <= len(tg) <= 4) or len(set(tg)) != len(tg) or any(s not in alive or s == p.seat for s in tg):
            raise ValueError("Pilih 2–4 pemain lain yang masih hidup.")
        _consume(p, "trial", src)
        log_votes(m, tally(m))                                   # suara putaran pertama dicatat sebelum direset
        m.tl(f"{m.lab(p.seat)} mengadakan sidang khusus. Kandidat: {', '.join(m.lab(s) for s in tg)}.", "act", [p.seat, *tg])
        m.mine(p.seat, f"Kamu mengadakan sidang khusus untuk {', '.join(m.lab(s, role=False) for s in tg)}.")
        v.candidates, v.choices, v.override = tg, {}, None      # override batal tetapi tidak hangus
        v.stage, v.round_no = "voting", v.round_no + 1
        m.log(f"Hakim mengadakan sidang khusus! Kandidat: {', '.join(map(str, tg))}. Suara direset; semua wajib memilih.")
        return "Sidang dimulai."
    log_votes(m, tally(m))                                       # suara yang sempat masuk tetap tercatat di lini masa
    p.st["uses"]["cancel"] -= 1
    v.cancelled = True                                           # hasilnya diumumkan Room._resolve_vote: tanpa eksekusi, tanpa pengulangan
    m.tl(f"{m.lab(p.seat)} membatalkan sesi voting; hari ini tidak ada yang dieksekusi.", "act", [p.seat])
    m.mine(p.seat, "Kamu membatalkan sesi voting hari ini.")
    return "Voting dibatalkan."


def weight(m: Match, p: P) -> int:
    return p.votes + p.st.get("trait_vote", 0)


def vote_block_reason(m: Match, p: P) -> str | None:
    """Alasan menu voting pemain dinonaktifkan (jatah vote < 1 dan tidak ada vote tambahan Althea), atau None bila boleh memilih."""
    if weight(m, p) >= 1 or p.st.get("althea", {}).get("vote"):
        return None
    return "Jatah votemu 0, jadi menu voting dinonaktifkan."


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
    if v.cancelled:
        res = {**tl, "eliminated": None, "text": messages.CANCEL_VOTE, "tie": False, "cancelled": True}
        m.last_vote = res
        return res
    log_votes(m, tl)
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
    if note:
        m.tl(note, "vote")
    if elim is not None:
        asked, redirected = elim, False
        s = m.p(elim)
        if s.role == "Survivor" and s.st["uses"].get("redirect", 0) > 0:
            pool = [x.seat for x in m.alive() if x.seat != elim]
            if pool:
                s.st["uses"]["redirect"] -= 1
                elim = rng.choice(pool)
                redirected = True
                m.note(asked, f"Eliminasimu dialihkan ke pemain {elim}.", "result")
                m.tl(f"{m.lab(asked)} mengalihkan eksekusinya ke {m.lab(elim)}.", "act", [asked, elim])
                m.mine(asked, f"Kamu mengalihkan eliminasimu ke {m.lab(elim, role=False)}.")
        victim = m.p(elim)
        if victim.role == "Trait":
            victim.st["voted_out"] = True
        if victim.role == "Penipu":
            m.penipu_win = elim
        dead = m.kill(elim, ["vote_redirect" if redirected else "vote"])
        text = ("Override Warga Desa Wanita! " if via_override else "") + " ".join(m.death_line(d) for d in dead)   # + kematian berantai (mis. Althea)
        how = "override Warga Desa Wanita" if via_override else f"{totals.get(asked, 0)} suara"
        m.tl(f"{m.lab(elim)} dieksekusi ({how})" + (f", dialihkan dari {m.lab(asked)}" if redirected else "") + ".", "death", [elim])
    res = {**tl, "eliminated": elim, "text": text, "tie": tie}
    m.last_vote = res
    return res


# ---------------------------------------------------------------- pasca-voting & info
def impostor_targets(m: Match, imp: P) -> list[int]:
    """Korban sah Impostor: pemain hidup yang bukan sekutunya (roster Tim Jahat, termasuk Mata-mata penyusup yang belum terungkap)."""
    allies = allies_of(m, imp)
    return [x.seat for x in m.alive() if x.seat != imp.seat and x.faction != EVIL and x.seat not in allies]


def impostor_kill(m: Match, imp: P, target: int) -> None:
    """Pembunuhan Impostor bersifat OPSIONAL (tidak ada pilihan otomatis)."""
    if target not in impostor_targets(m, imp):
        raise ValueError("Target Impostor tidak valid.")
    dead = m.kill(target, ["impostor"])
    imp.st["kills"] += 1
    if imp.st.pop("conceal", False):
        pass                                    # buff Althea: pembunuhan ini tidak mengungkap identitas
    else:
        imp.st["reveal_next"] = True
    m.tl(f"{m.lab(imp.seat)} membunuh {m.lab(target)} setelah voting.", "death", [imp.seat, target])
    m.mine(imp.seat, f"Kamu membunuh {m.lab(target, role=False)} setelah voting.")
    for d in dead:
        m.morning_queue.append(m.death_line(d))
        if d == target:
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

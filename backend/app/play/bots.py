"""Strategi bot. Sengaja dipisah dari aturan: bot hanya memilih dari prompt yang sah (slot) dan memakai
informasi yang memang dimiliki pemain tersebut (catatan privat), tidak pernah mengintip state."""
from __future__ import annotations

import random

from ..roles import ROLE_BY_NAME
from .abilities import night_slots, soul_slot
from .core import EVIL, GOOD, Match, P
from . import day

BOT_NAMES = ["Arya", "Bima", "Citra", "Dewi", "Eka", "Fajar", "Gita", "Hana", "Indra", "Joko", "Kirana", "Laras", "Mira", "Nando"]


def known_roles(m: Match, p: P) -> dict[int, str]:
    out = dict(m.knowledge[p.seat])
    for x in m.players:
        if not x.alive and x.revealed:
            out[x.seat] = x.role
    return out                                  # roster rekan Tim Jahat sudah tercatat di m.knowledge saat saling kenal


def _faction(role: str) -> str:
    return ROLE_BY_NAME[role].faction


def _hostile(role: str) -> bool:
    """Role yang bagi bot layak dicurigai/diserang. Althea yang diketahui (menempel pada timku atau hostku) bukan musuh."""
    return role != "Althea" and _faction(role) != GOOD


def _pick(rng: random.Random, pool: list[int], prefer: list[int] | None = None, k: int = 1) -> list[int]:
    pref = [s for s in (prefer or []) if s in pool]
    base = pref if pref else pool
    return rng.sample(base, min(k, len(base)))


def night_choices(m: Match, p: P, rng: random.Random) -> list[tuple[str, dict]]:
    kn = known_roles(m, p)
    evil_known = [s for s, r in kn.items() if _hostile(r) and m.p(s).alive and s != p.seat]
    good_known = [s for s, r in kn.items() if _faction(r) == GOOD and m.p(s).alive and s != p.seat]
    out = []
    for s in night_slots(m, p):
        sid, ab, kind = s["id"], s["id"].split("@")[0], s["kind"]
        tg, mx = s["targets"], max(1, s["max"])
        if not tg and kind != "confirm" and not s["options"]:
            continue
        if kind == "confirm":
            gone = sum(1 for x in m.players if not x.alive)
            go = {"detect": 0.45, "sacrifice": 0.2 if m.night_no > 1 else 0.0, "dream": 0.2, "shadow_transfer": 1.0, "althea_activate": 1.0,
                  "mass_heal": min(0.5, 0.06 * gone)}          # Cassel menunggu sampai cukup banyak pemain gugur
            out.append((sid, {} if rng.random() < go.get(ab, 0.3) else {"skip": True}))
            continue
        if kind == "choice" and ab.startswith("potion_make"):
            out.append((sid, {"option": rng.choice(["poison", "cure", "cure"])}))
            continue
        if ab == "shoot":
            tgs = [x for x in evil_known if x in tg]
            out.append((sid, {"targets": tgs[:mx]} if tgs and rng.random() < 0.9 else {"skip": True}))
            continue
        if ab == "poison_use":
            tgs = [x for x in evil_known if x in tg]
            out.append((sid, {"targets": tgs[:mx]} if tgs else {"skip": True}))
            continue
        if ab in ("cure_use", "heal"):
            # bot tidak boleh mengintip HP pemain lain: pilih rekan yang diketahui baik, atau diri sendiri/acak
            pool = ([p.seat] if p.seat in tg and rng.random() < 0.35 else []) or good_known or tg
            out.append((sid, {"targets": _pick(rng, tg, pool, mx)}))
            continue
        if ab == "curse_hold":
            # tahan kutukan pada Thorn yang diketahui saat Dukun sekarat (supaya tidak memantul); selebihnya sesekali acak
            hold = [x for x in tg if kn.get(x) == "Thorn" and p.hp <= 4] or [x for x in tg if rng.random() < 0.1]
            out.append((sid, {"targets": hold} if hold else {"skip": True}))
            continue
        if ab == "trait_kill":
            tgs = [x for x in evil_known if x in tg]
            out.append((sid, {"targets": tgs[:1]} if tgs and rng.random() < 0.5 else {"skip": True}))
            continue
        if ab == "ghost_suicide":
            # Bunuh diri hanya sesekali dan hanya bila ia tahu masih ada rekan jahat yang hidup (bila ia rekan terakhir, permainan langsung berakhir).
            mates = [x for x, r in kn.items() if _faction(r) == EVIL and m.p(x).alive and x != p.seat]
            tgs = _pick(rng, tg, good_known, 1)
            out.append((sid, {"targets": tgs} if mates and tgs and rng.random() < 0.35 else {"skip": True}))
            continue
        if ab == "protect":
            tgs = ([p.seat] if rng.random() < 0.3 and p.seat in tg else _pick(rng, tg, good_known, mx))
            out.append((sid, {"targets": tgs[:mx]}))
            continue
        prefer = good_known if p.faction == EVIL or ab in ("claw", "sorc_attack", "greed_attack") else evil_known
        if ab in ("divine", "sorc_divine", "trait_inspect"):
            prefer = [x for x in tg if x not in kn]
        pay: dict = {"targets": _pick(rng, tg, prefer, mx if ab in ("divine", "sorc_divine", "protect", "visit") else 1)}
        if kind == "choice":
            pay["option"] = rng.choice([o["value"] for o in s["options"]])
        if s["flags"]:
            pay["flags"] = [f["key"] for f in s["flags"] if rng.random() < 0.6]      # bot memakai opsi (mis. kutukan) hanya kadang-kadang
        out.append((sid, pay))
    # Awakening: hanya satu skill warisan per malam (server menolak yang kedua) — termasuk yang sudah dikirim pada panggilan sebelumnya
    final = []
    used_inherited = any(k.endswith("@inh") and not v.get("skip") for k, v in m.intents.get(p.seat, {}).items())
    for sid, pay in out:
        if sid.endswith("@inh") and not pay.get("skip"):
            if used_inherited:
                continue
            used_inherited = True
        final.append((sid, pay))
    return final


def soul_choice(m: Match, p: P, dead: list[int], rng: random.Random) -> dict | None:
    s = soul_slot(m, p, dead)
    if not s:
        return None
    kn = known_roles(m, p)
    good = [d for d in dead if d in kn and _faction(kn[d]) == GOOD]
    return {"targets": good[: s["max"]]} if good else None


def vote_choice(m: Match, p: P, rng: random.Random) -> dict:
    v = m.vote
    alive = [x.seat for x in m.alive()]
    kn = known_roles(m, p)
    cand = v.candidates
    pool = cand if cand is not None else alive
    others = [s for s in pool if s != p.seat]
    flags = ["althea"] if p.st.get("althea", {}).get("vote") and (rng.random() < 0.5 or day.weight(m, p) < 1) else []
    if p.role == "Penipu" and cand is None:
        return {"option": "vote", "targets": [p.seat], "flags": []}
    if p.faction == EVIL:
        bad = [s for s in others if not (s in kn and (_faction(kn[s]) == EVIL or kn[s] == "Althea"))]      # hanya rekan yang memang ia kenal
        target = _pick(rng, bad or others or pool, bad)
    else:
        sus = [s for s in others if s in kn and _hostile(kn[s])]
        target = _pick(rng, others or pool, sus)
    if cand is None:
        if p.role == "Penghasut" and rng.random() < 0.4:
            return {"option": "store"}
        if not [s for s in target if s in kn and _hostile(kn[s])] and rng.random() < 0.15:
            return {"option": "skip"}
    elif p.role == "Penghasut" and rng.random() < 0.3:
        return {"option": "abstain"}
    return {"option": "vote", "targets": target, "flags": flags if target else []}


def special_choice(m: Match, p: P, rng: random.Random) -> list[tuple[str, dict]]:
    out = []
    kn = known_roles(m, p)
    evil_known = [s for s, r in kn.items() if _hostile(r) and m.p(s).alive and s != p.seat]
    for pr in day.vote_prompts(m, p):
        pid = pr["id"]
        ab = pid.split("@")[0]
        if ab == "override" and evil_known and rng.random() < 0.7:
            tg = [s for s in evil_known if s in pr["targets"]]
            if tg:
                out.append((pid, {"targets": tg[:1]}))
        elif ab == "trial" and rng.random() < 0.15:
            out.append((pid, {"targets": rng.sample(pr["targets"], min(3, len(pr["targets"])))}))
        elif ab == "cancel" and rng.random() < 0.1:
            out.append((pid, {}))
    return out


def impostor_choice(m: Match, p: P, rng: random.Random) -> int | None:
    """Pembunuhan Impostor opsional: bot kadang memilih tidak membunuh (None)."""
    ts = day.impostor_targets(m, p)
    if not ts or rng.random() < 0.3:
        return None
    return rng.choice(ts)


def chat_line(m: Match, p: P, rng: random.Random) -> str | None:
    if rng.random() > 0.45:
        return None
    kn = known_roles(m, p)
    others = [x.seat for x in m.alive() if x.seat != p.seat]
    if not others:
        return None
    sus = [s for s, r in kn.items() if _hostile(r) and m.p(s).alive and s != p.seat]
    if p.faction == EVIL:
        s = rng.choice([o for o in others if not (o in kn and (_faction(kn[o]) == EVIL or kn[o] == "Althea"))] or others)
        return rng.choice([f"Aku curiga sama {s}.", f"Menurutku {s} aneh dari tadi.", f"{s} terlalu diam, hati-hati.", "Jangan buru-buru voting, kumpulkan info dulu."])
    if sus and rng.random() < 0.7:
        return rng.choice([f"Aku curiga sama {sus[0]}.", f"Kita vote {sus[0]} aja.", f"{sus[0]} mencurigakan."])
    s = rng.choice(others)
    return rng.choice(["Halo semua.", "Ada yang punya info?", f"Menurut kalian {s} gimana?", "Aku warga biasa, serius.", f"Aku ragu sama {s}.", "Skip dulu kalau belum yakin."])

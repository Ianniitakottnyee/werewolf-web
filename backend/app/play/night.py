"""Resolusi malam: urutan Dream Maker -> Penjaga -> Victim -> damage -> heal -> Thorn -> cek mati -> Soulweaver -> efek lanjutan."""
from __future__ import annotations

import copy
import random
from collections import Counter

from .abilities import INSTANT, ROLE_ABS, recruit_available
from .core import EVIL, GOOD, NEUTRAL, Match, P, fl

CAUSE = {"claw": "serangan fisik", "greed": "serangan fisik", "legend": "serangan fisik", "release": "serangan fisik",
         "sorc": "serangan sihir", "ghost": "serangan sihir", "dukun": "serangan sihir", "drain": "penghisapan",
         "cassel": "penghisapan", "poison": "racun", "curse": "kutukan", "shoot": "tembakan", "trait": "serangan murni",
         "shadow": "serangan Tim Jahat", "thorn": "pantulan duri", "vampir_fail": "kehabisan nyawa",
         "victim": "pengorbanan Victim", "hunter": "salah sasaran"}
INFO_AB = {"detect", "visit"}
# Aksi serang Tim Jahat. Jika sasarannya Mata-mata yang belum terungkap (bagi penyerang), aksi dibatalkan seperti engine lama.
EVIL_ATTACK = {"claw", "sorc_attack", "greed_attack", "ghost_attack", "dukun_attack", "release", "shadow_transfer"}


def _collect(m: Match):
    acts = []
    for seat, slots in m.intents.items():
        x = m.p(seat)
        if not (x.alive or x.role == "Ghost"):
            continue
        for sid, it in slots.items():
            if it.get("skip") or sid.split("@")[0] in INSTANT:
                continue
            ab, _, src = sid.partition("@")
            acts.append((x, ab, src, it))
    return acts


def _consume(x: P, ab: str, src: str) -> None:
    if src == "inh":
        x.st["inherit"][ab] = x.st["inherit"].get(ab, 0) - 1
    elif src == "old":
        x.st["old_armed"] = False
    elif ab in x.st["uses"]:
        x.st["uses"][ab] -= 1


def _disarm_if_double(x: P, it: dict) -> None:
    if len(it["targets"]) == 2 and x.st.get("althea", {}).get("armed"):
        x.st["althea"]["armed"] = False


def describe(ab: str, it: dict) -> str:
    names = {"claw": "menyerang", "sorc_attack": "menyerang dengan sihir", "greed_attack": "menyerang", "ghost_attack": "menyerang dari alam baka",
             "dukun_attack": "menyerang dengan sihir", "legend_kill": "menyerang", "release": "melepas damage tersimpan", "drain": "menghisap",
             "shoot": "menembak", "trait_kill": "membunuh", "protect": "melindungi", "heal": "menyembuhkan", "visit": "mengunjungi",
             "poison_use": "meracuni", "cure_use": "mengobati", "recruit": "merekrut", "shadow_transfer": "berpindah tubuh",
             "sacrifice": "berkorban", "dream": "membuat malam mimpi", "detect": "mendeteksi aktivitas", "potion_once": "memakai ramuan",
             "divine": "menerawang", "sorc_divine": "meramal", "trait_inspect": "menyelidiki", "potion_make": "membuat ramuan",
             "potion_make2": "membuat ramuan", "attach": "menempel", "althea_activate": "mengaktifkan buff", "shadow_attach": "menempel"}
    t = it.get("targets") or []
    return names.get(ab, ab) + (" → pemain " + ", ".join(map(str, t)) if t else "")


def resolve_night(m: Match, revive: list[int] | None = None, soul: dict[int, list[int]] | None = None) -> dict:
    """`soul` = {aktor Soulweaver/Awakening: [seat yang dihidupkan]}; pemakaian dikurangi di sini (sebelum rekrutmen Myth)."""
    rng = random.Random(f"{m.seed}:{m.night_no}")
    N = m.night_no
    if soul is not None:
        revive = [s for tg in soul.values() for s in tg]
    revive = revive if revive is not None else list(m.revive_choice)
    acts = _collect(m)
    dream = any(ab == "dream" for _, ab, _, _ in acts)
    if dream:
        revive, soul = [], None          # kebangkitan Soulweaver termasuk aksi non-informasi: batal saat malam mimpi
    report: dict = {"dream": dream, "died": {}, "saved": [], "hidden": []}
    active_seats, actions_by_seat = [], {}
    for seat, slots in m.intents.items():
        real = [(sid.split("@")[0], it) for sid, it in slots.items() if not it.get("skip")]
        if real:
            active_seats.append(seat)
            actions_by_seat[seat] = describe(*real[0])
    active_seats.sort()

    pk: list[dict] = []
    protect: set[int] = set()
    heals, shots, visits, recruits, poisons, cures = [], [], [], [], [], []
    sacrifice: P | None = None
    detect_users: list[P] = []
    transfers: list[P] = []

    def add(src: int | None, tgt: int, amt: int, kind: str, tag: str) -> None:
        pk.append({"src": src, "tgt": tgt, "amt": amt, "kind": kind, "tag": tag, "ok": False})

    for x, ab, src, it in acts:
        tg = it["targets"]
        if ab == "dream":
            _consume(x, ab, src)
            continue
        if ab == "detect":
            _consume(x, ab, src)
            detect_users.append(x)
            continue
        if dream and ab not in INFO_AB:
            continue
        if ab in EVIL_ATTACK and x.faction == EVIL and x.seat not in m.spy_known:
            hit = [x.st["shadow_host"]] if ab == "shadow_transfer" else tg
            spy = next((s for s in hit if m.p(s).role == "Mata-mata"), None)
            if spy is not None:
                m.knowledge[x.seat][spy] = "Mata-mata"
                m.note(x.seat, f"Serangan ke pemain {spy} dibatalkan: ia adalah Mata-mata yang belum terungkap oleh Sorcerer.", "warn")
                continue
        if ab == "visit":
            visits.append((x, tg))
            _disarm_if_double(x, it)
        elif ab == "protect":
            protect.update(tg)
            _disarm_if_double(x, it)
            _consume(x, ab, src)
        elif ab == "heal":
            heals += [(x, s) for s in tg]
            _disarm_if_double(x, it)
            _consume(x, ab, src)
        elif ab == "shoot":
            for s in tg:
                add(x.seat, s, 999, "true", "shoot")
                shots.append((x, s))
            _disarm_if_double(x, it)
            _consume(x, ab, src)
        elif ab == "sacrifice":
            sacrifice = x
        elif ab == "claw":
            boost = it.get("option") == "boost"
            add(x.seat, tg[0], 16 if boost else 8, "physical", "claw")
            if boost:
                x.st["althea"]["armed"] = False
        elif ab == "sorc_attack":
            add(x.seat, tg[0], 10, "magic", "sorc")
        elif ab == "greed_attack":
            add(x.seat, tg[0], 3 + 2 * (N - 1) + x.st.get("bonus", 0), "physical", "greed")
        elif ab == "ghost_attack":
            add(x.seat, tg[0], 6 if x.st.get("ghost_dmg") else 4, "magic", "ghost")
        elif ab == "dukun_attack":
            add(x.seat, tg[0], 4, "magic", "dukun")
            if "curse" in it.get("flags", []) and tg[0] not in m.curses:
                m.curses[tg[0]] = {"by": x.seat, "amt": 3 if x.st.get("curse_amt") else 2, "since": N}
        elif ab == "legend_kill":
            add(x.seat, tg[0], 10, "physical", "legend")
        elif ab == "release":
            add(x.seat, tg[0], x.st["stored"] * 10, "physical", "release")
            x.st["stored"] = 0
        elif ab == "drain":
            boost = it.get("option") == "boost"
            add(x.seat, tg[0], 6 if boost else 3, "magic", "drain")
            if boost:
                x.st["althea"]["armed"] = False
        elif ab == "trait_kill":
            add(x.seat, tg[0], 999, "true", "trait")
            x.st["uses"]["kill"] -= 1
        elif ab == "shadow_transfer":
            host = x.st["shadow_host"]
            add(x.seat, host, 999, "true", "shadow")
            transfers.append(x)
        elif ab == "recruit":
            recruits.append((x, tg[0]))
        elif ab == "poison_use":
            poisons += [(x, s) for s in tg]
            x.st["potions"]["poison"] -= len(tg)
        elif ab == "cure_use":
            cures += [(x, s) for s in tg]
            x.st["potions"]["cure"] -= len(tg)
        elif ab == "potion_once":
            (poisons if it["option"] == "poison" else cures).append((x, tg[0]))
            _consume(x, ab, src)

    if not dream:
        for c in m.players:  # Cassel menghisap 0,1 (0,2 dengan buff) dari semua pemain ber-HP > 0,3
            if c.alive and c.role == "Cassel":
                amt = c.st.get("drain_amt", 1)
                for v in m.alive():
                    if v.seat != c.seat and v.hp > 3:
                        add(c.seat, v.seat, amt, "magic", "cassel")
        for tgt, cu in list(m.curses.items()):
            if cu["since"] < N and m.p(tgt).alive:
                add(cu["by"], tgt, cu["amt"], "magic", "curse")

    # 2. Penjaga: blokir seluruh physical damage pada target terlindungi.
    pk = [k for k in pk if not (k["kind"] == "physical" and k["tgt"] in protect)]
    # Racun & obat pada target sama saling membatalkan.
    for s in {t for _, t in poisons} & {t for _, t in cures}:
        while any(t == s for _, t in poisons) and any(t == s for _, t in cures):
            poisons.remove(next(p for p in poisons if p[1] == s))
            cures.remove(next(c for c in cures if c[1] == s))
    for x, s in poisons:
        add(x.seat, s, 20, "magic", "poison")

    def loss(tgt: int) -> int:
        return sum(k["amt"] for k in pk if k["tgt"] == tgt and k["kind"] != "true")

    # 3. Victim.
    victim_dies: P | None = None
    if sacrifice is not None and sacrifice.alive:
        true_t = {k["tgt"] for k in pk if k["kind"] == "true"}
        saved = sorted(t for t in {k["tgt"] for k in pk}
                       if t != sacrifice.seat and m.p(t).alive and (t in true_t or m.p(t).hp - loss(t) <= 0))
        pk = [k for k in pk if k["tgt"] not in saved]
        for t in saved:
            m.p(t).hp = 1
            m.note(t, "Kamu terselamatkan oleh pengorbanan Victim dan tersisa 0,1 HP.", "result")
        al = sacrifice.st.get("althea")
        if al and al.get("armed") and m.p(al["by"]).alive and sacrifice.st["uses"].get("sacrifice", 0) == 1 and not sacrifice.st.get("sub_done"):
            sacrifice.st["sub_done"] = True
            report["died"].update({al["by"]: ["menggantikan pengorbanan Victim"]})
            m.kill(al["by"], ["menggantikan pengorbanan Victim"])
            m.log("Althea menggantikan pengorbanan pertama Victim; Victim tetap hidup.")
        else:
            sacrifice.st["uses"]["sacrifice"] = sacrifice.st["uses"].get("sacrifice", 1) - 1
            victim_dies = sacrifice
        report["saved"] = saved
        m.log(f"Victim mengorbankan diri. Pemain yang seharusnya gugur diselamatkan: {', '.join(map(str, saved)) or 'tidak ada'}.")

    # Vampir & Cassel memulihkan HP sebelum menerima damage (sebesar damage aktual yang berhasil dihisap).
    ok_vampir: set[int] = set()
    for k in pk:
        if k["tag"] in ("drain", "cassel"):
            v, tg_ = m.p(k["src"]), m.p(k["tgt"])
            actual = min(k["amt"], tg_.hp)
            if tg_.alive and v.alive and actual > 0:
                v.hp = min(v.max_hp, v.hp + actual)
                k["ok"] = True
                ok_vampir.add(v.seat)
    vampir_fail = []
    if not dream:
        for v in m.alive():
            if v.role == "Vampir" and v.seat not in ok_vampir:
                v.hp -= 1
                if v.hp <= 0:
                    vampir_fail.append(v.seat)

    # 4. Seluruh damage masuk bersamaan.
    pre: dict[int, int] = {}
    for tgt in sorted({k["tgt"] for k in pk}):
        x = m.p(tgt)
        if x.alive:
            pre[tgt] = x.hp
            x.hp -= loss(tgt)
    true_t = {k["tgt"] for k in pk if k["kind"] == "true"}
    dead_now: dict[int, list[str]] = {}
    for tgt in pre:
        x = m.p(tgt)
        if tgt in true_t or x.hp <= 0:
            if x.st.get("immune"):
                x.st["immune"] = 0
                x.hp = max(x.hp, 1)
                m.note(tgt, "Imunitas malam Althea aktif dan mencegah kematianmu.", "result")
                continue
            dead_now[tgt] = [CAUSE[k["tag"]] for k in pk if k["tgt"] == tgt]
    for s in vampir_fail:
        dead_now.setdefault(s, []).append(CAUSE["vampir_fail"])
    if victim_dies is not None:
        dead_now.setdefault(victim_dies.seat, []).append(CAUSE["victim"])
    for x in transfers:
        dead_now.setdefault(x.seat, []).append("berpindah ke tubuh target")
        x.st["transferred"] = True
    for s, cs in dead_now.items():
        for d in m.kill(s, cs, hide_role=m.p(s).role == "Bayangan" and s in {x.seat for x in transfers}):
            report["died"].setdefault(d, m.p(d).st.get("death_causes", cs))

    # 5. Healing (hanya untuk yang selamat dari fase damage).
    healed: set[int] = set()
    for x, s in heals:
        tg_ = m.p(s)
        amt = rng.randint(x.st.get("heal_min", 2), 7)
        if tg_.alive:
            tg_.hp = min(tg_.max_hp, tg_.hp + amt)
            healed.add(x.seat)
            m.note(x.seat, f"Kamu menyembuhkan pemain {s} sebesar {str(fl(amt)).replace('.', ',')} HP.", "result")
    for s, n in Counter(t for _, t in cures).items():
        if m.p(s).alive:
            m.p(s).hp = min(m.p(s).max_hp, m.p(s).hp + 10 * n)
    for d in m.players:
        if d.alive and d.role == "Dokter" and d.seat not in healed:
            d.st["heal_min"] = min(7, d.st["heal_min"] + 1)

    # 6. Pantulan Thorn (dihitung per penyerang).
    refl: Counter = Counter()
    for tgt, pre_hp in pre.items():
        th = m.p(tgt)
        mult = th.st.get("thorn") or (1 if th.role == "Thorn" else 0)
        if not mult:
            continue
        mult = 2 if th.st.get("thorn_x2") or mult == 2 else 1
        for k in pk:
            if k["tgt"] == tgt and k["src"] is not None and k["src"] != tgt and k["amt"] > 0:
                refl[k["src"]] += (pre_hp if tgt in dead_now else min(k["amt"], pre_hp)) * mult
    for a_seat, amt in refl.items():
        a = m.p(a_seat)
        if not a.alive:
            continue
        a.hp -= amt
        if a.hp <= 0:
            if a.st.get("immune"):
                a.st["immune"] = 0
                a.hp = 1
                continue
            for d in m.kill(a_seat, [CAUSE["thorn"]]):
                report["died"].setdefault(d, [CAUSE["thorn"]])
    for x in m.players:
        if x.alive and x.hp < 0:
            x.hp = 0

    # 7. Pemburu salah sasaran, Trait, Vampir.
    for x, s in shots:
        if x.alive and s in report["died"] and m.p(s).faction == GOOD and m.p(s).alive is False:
            for d in m.kill(x.seat, [CAUSE["hunter"]]):
                report["died"].setdefault(d, [CAUSE["hunter"]])
    for k in pk:
        if k["tag"] == "trait" and k["tgt"] in dead_now:
            tr = m.p(k["src"])
            tr.st["kills"] += 1
            tr.revealed = True
            m.log(f"Pemain {k['tgt']} ({m.p(k['tgt']).role}) tewas oleh true damage. Pelakunya terungkap: pemain {tr.seat} adalah Trait.")
        if k["tag"] == "drain" and k["ok"] and k["tgt"] in dead_now:
            m.p(k["src"]).st["drain_kills"] += 1

    # 8. Soulweaver menghidupkan kembali.
    for actor, tg in (soul or {}).items():
        a, n_ok = m.p(actor), 0
        for s in tg:
            x = m.p(s)
            if not x.alive:
                x.alive, x.hp = True, 1
                x.st.pop("death_causes", None)
                n_ok += 1
                report.setdefault("revived", []).append(s)
        if n_ok:
            if a.role == "Awakening":
                a.st["inherit"]["revive"] -= n_ok
            elif "revive" in a.st["uses"]:
                a.st["uses"]["revive"] -= n_ok
    for s in ([] if soul is not None else revive):
        x = m.p(s)
        if not x.alive:
            x.alive, x.hp = True, 1
            x.st.pop("death_causes", None)
            report.setdefault("revived", []).append(s)
    # 9. Efek lanjutan: rekrutmen Myth.
    for myth, s in recruits:
        tg_ = m.p(s)
        if tg_.alive and myth.alive and recruit_available(myth, N) > 0 and tg_.role not in ("Legend", "Myth"):
            prev = tg_.role
            keep = {k: v for k, v in tg_.st.items() if k in ("althea", "host")}
            tg_.st = {"uses": {}, "converted_from": prev, **keep}
            tg_.role, tg_.faction, tg_.votes, tg_.max_hp = "Legend", NEUTRAL, 1, tg_.hp
            myth.st["uses"]["recruit"] -= 1
            myth.st["recruit_used"] = myth.st.get("recruit_used", 0) + 1
            m.knowledge[s][myth.seat] = "Myth"
            m.knowledge[myth.seat][s] = "Legend"
            m.note(s, f"Kamu direkrut Myth (pemain {myth.seat}) dan kini adalah Legend. Skill lamamu hilang; kamu membunuh 1 pemain tiap malam.", "result")
            m.note(myth.seat, f"Rekrutmen berhasil: pemain {s} ({prev}) kini Legend.", "result")
    # Hasil informasi.
    for x, targets in visits:
        for s in targets:
            if s in report["died"]:
                killers = sorted({k["src"] for k in pk if k["tgt"] == s and k["src"] is not None and k["amt"] > 0})
                txt = ", ".join(f"pemain {a} ({m.p(a).role})" for a in killers) or "tidak diketahui"
                m.note(x.seat, f"Pengintaian: pemain {s} terbunuh malam ini. Pelaku: {txt}.", "result")
            else:
                m.note(x.seat, f"Pengintaian: pemain {s} tidak terbunuh malam ini.", "result")
        if x.role == "Mata-mata":
            for e in m.alive():
                if e.faction == EVIL:
                    m.note(e.seat, f"Terlihat aksi menyerang dari pemain {x.seat} ke pemain {', '.join(map(str, targets))}; dianggap sekutu tim jahat.", "info")
    for x in detect_users:
        lst = [s for s in active_seats if s != x.seat]
        x.st["detect_list"] = lst
        x.st["detect_actions"] = {s: actions_by_seat[s] for s in lst}
        m.note(x.seat, "Deteksi: pemain yang beraksi malam ini: " + (", ".join(map(str, lst)) or "tidak ada") + ". Pilih satu untuk diketahui aksinya.", "result")
    report["active"] = active_seats
    return report


def preview_deaths(m: Match) -> list[int]:
    c = copy.deepcopy(m)
    rep = resolve_night(c, revive=[])
    return sorted(rep["died"])


def morning(m: Match) -> None:
    """Efek pagi: regenerasi, pengungkapan Impostor, informasi tim jahat setelah malam pertama."""
    for x in m.alive():
        reg = x.st.get("regen", 0) if x.role in ("Warga Desa Pria", "Awakening") else 0
        if reg:
            x.hp = min(x.max_hp, x.hp + reg)
    for x in m.players:
        if x.st.pop("reveal_next", False):
            x.revealed = True
            m.log(f"Identitas terungkap: pemain {x.seat} ({x.name}) adalah Impostor.")
    if m.night_no == 1:
        evil = [x for x in m.players if x.faction == EVIL]
        m.evil_known = True
        for e in evil:
            # Roster dibekukan: bila rekan kelak direkrut Myth, tampilan rekan tidak berubah (tidak membocorkan perekrutan).
            m.evil_mates[e.seat] = {o.seat for o in evil if o.seat != e.seat}
            for o in evil:
                if o.seat != e.seat:
                    m.knowledge[e.seat][o.seat] = o.role
            others = ", ".join(f"pemain {o.seat} ({o.role})" for o in evil if o.seat != e.seat)
            m.note(e.seat, f"Rekan Tim Jahat: {others}.", "result")
            for line in m.sorc_night1:
                if e.role != "Sorcerer":
                    m.note(e.seat, line, "result")
                    import re
                    mm = re.search(r"pemain (\d+) adalah ([\w\- ]+)\.", line)
                    if mm:
                        m.knowledge[e.seat][int(mm.group(1))] = mm.group(2)
            if m.sorc_pending_spy:
                m.spy_known.add(e.seat)
                m.note(e.seat, "Sorcerer mengungkap Mata-mata malam tadi; kini boleh diserang.", "result")

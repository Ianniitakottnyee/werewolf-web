"""Resolusi malam: urutan Dream Maker -> Penjaga -> Victim -> damage -> heal -> Thorn -> cek mati -> Soulweaver -> efek lanjutan.

Setiap langkah juga ditulis ke lini masa lengkap (`m.tl`) dan, bila menyangkut pemain tertentu, ke log aksi pribadinya
(`m.mine`). Penyebab kematian disimpan sebagai kunci (lihat messages.PHRASE).
"""
from __future__ import annotations

import copy
import random
import re
from collections import Counter

from ..roles import ROLE_BY_NAME, ROLES
from .abilities import INSTANT, althea_share, althea_share_new_legend, myth_team_share, recruit_available
from .core import EVIL, GOOD, NEUTRAL, Match, P, fl
from .messages import hp as hp_txt

# tag damage -> kunci penyebab kematian (messages.PHRASE)
TAG_CAUSE = {"claw": "phys", "greed": "phys", "release": "phys", "shadow": "phys", "legend": "legend",
             "sorc": "magic", "ghost": "magic", "dukun": "magic", "drain": "drain", "cassel": "cassel",
             "poison": "poison", "curse": "curse", "shoot": "shoot", "trait": "trait", "thorn": "thorn",
             "vampir_fail": "starve", "victim": "victim", "hunter": "hunter"}
TAG_TXT = {"claw": "cakaran", "greed": "serangan Greed", "release": "damage tersimpan Penghasut", "shadow": "pengambilalihan Bayangan",
           "legend": "serangan Legend", "sorc": "sihir Sorcerer", "ghost": "serangan arwah", "dukun": "sihir Dukun",
           "drain": "penghisapan", "cassel": "isapan Cassel", "poison": "racun", "curse": "kutukan Dukun", "shoot": "tembakan",
           "trait": "belati Trait"}
INFO_AB = {"detect", "visit"}
VERB = {"claw": "mencakar {t}", "sorc_attack": "menyerang {t} dengan sihir", "greed_attack": "menyerang {t} dengan keserakahan",
        "ghost_attack": "menyerang {t} dari alam baka", "ghost_suicide": "bunuh diri, lalu menyerang {t} dari wujud arwah",
        "dukun_attack": "menyerang {t} dengan sihir hitam", "legend_kill": "memburu {t}",
        "release": "melepas damage tersimpan ke {t}", "drain": "menghisap {t}", "shoot": "menembak {t}",
        "trait_kill": "menusuk {t} dengan belati takdir", "protect": "melindungi {t}", "heal": "merawat {t}", "visit": "mengintai {t}",
        "poison_use": "meracuni {t}", "cure_use": "memberi obat kepada {t}", "recruit": "merekrut {t}", "potion_once": "memakai ramuan pada {t}",
        "curse_hold": "menahan kutukan pada {t} malam ini"}
NO_TARGET = {"detect": "memakai Deteksi Aktivitas", "sacrifice": "mengorbankan diri", "dream": "membuat Malam Mimpi",
             "shadow_transfer": "berpindah ke tubuh targetnya", "mass_heal": "memakai Pemulihan Massal"}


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
             "ghost_suicide": "bunuh diri dan menyerang", "dukun_attack": "menyerang dengan sihir", "legend_kill": "menyerang", "release": "melepas damage tersimpan", "drain": "menghisap",
             "shoot": "menembak", "trait_kill": "membunuh", "protect": "melindungi", "heal": "menyembuhkan", "visit": "mengunjungi",
             "poison_use": "meracuni", "cure_use": "mengobati", "recruit": "merekrut", "shadow_transfer": "berpindah tubuh",
             "sacrifice": "berkorban", "dream": "membuat malam mimpi", "detect": "mendeteksi aktivitas", "potion_once": "memakai ramuan",
             "divine": "menerawang", "sorc_divine": "meramal", "trait_inspect": "menyelidiki", "potion_make": "membuat ramuan",
             "potion_make2": "membuat ramuan", "attach": "menempel", "althea_activate": "mengaktifkan buff", "shadow_attach": "menempel",
             "curse_hold": "menahan kutukan", "mass_heal": "memulihkan massal"}
    t = it.get("targets") or []
    return names.get(ab, ab) + (" → pemain " + ", ".join(map(str, t)) if t else "")


def action_phrase(m: Match, ab: str, it: dict, roles: bool) -> str:
    """Kalimat predikat sebuah aksi malam, mis. 'mencakar Budi (Penerawang)'. `roles=False` untuk log pribadi (hanya nama)."""
    if ab in NO_TARGET:
        return NO_TARGET[ab]
    tg = it.get("targets") or []
    who = ", ".join(m.lab(s, role=roles) for s in tg)
    txt = VERB.get(ab, ab + " {t}").format(t=who).strip()
    if ab == "potion_once":
        txt = f"memakai ramuan {'racun' if it.get('option') == 'poison' else 'obat'} pada {who}"
    if it.get("option") == "boost":
        txt += " (diperkuat Althea)"
    if "curse" in (it.get("flags") or []):
        txt += " dan mengutuknya"
    return txt


def resolve_night(m: Match, revive: list[int] | None = None, soul: dict[int, list[int]] | None = None) -> dict:
    """`soul` = {aktor Soulweaver/Awakening: [seat yang dihidupkan]}; pemakaian dikurangi di sini (sebelum rekrutmen Myth)."""
    rng = random.Random(f"{m.seed}:{m.night_no}")
    N = m.night_no
    L = m.lab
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
        real = [(sid.split("@")[0], it) for sid, it in slots.items() if not it.get("skip") and sid.split("@")[0] != "curse_hold"]
        if real:
            active_seats.append(seat)
            actions_by_seat[seat] = describe(*real[0])
    active_seats.sort()

    pk: list[dict] = []
    protect: set[int] = set()
    protectors: dict[int, list[P]] = {}
    heals, shots, visits, recruits, poisons, cures = [], [], [], [], [], []
    sacrifice: P | None = None
    detect_users: list[P] = []
    transfers: list[P] = []
    held: set[tuple[int, int]] = set()          # (Dukun, korban) yang kutukannya ditahan malam ini
    mass: list[P] = []                          # Cassel yang memakai Pemulihan Massal malam ini
    suicides: list[P] = []                      # Ghost (buff Althea) yang bunuh diri malam ini dan langsung menyerang dari wujud arwah

    def add(src: int | None, tgt: int, amt: int, kind: str, tag: str) -> None:
        pk.append({"src": src, "tgt": tgt, "amt": amt, "kind": kind, "tag": tag, "ok": False})

    for x, ab, src, it in acts:
        tg = it["targets"]
        cancelled = dream and ab not in INFO_AB and ab != "dream"
        m.tl(f"{L(x.seat)} {action_phrase(m, ab, it, True)}" + (" (dibatalkan oleh Malam Mimpi)" if cancelled else ""), "act", [x.seat, *tg])
        m.mine(x.seat, f"Kamu {action_phrase(m, ab, it, False)}" + (", tetapi Malam Mimpi membatalkannya." if cancelled else "."))
        if ab == "dream":
            _consume(x, ab, src)
            continue
        if ab == "detect":
            _consume(x, ab, src)
            detect_users.append(x)
            continue
        if cancelled:
            continue
        if ab == "visit":
            visits.append((x, tg))
            _disarm_if_double(x, it)
        elif ab == "protect":
            protect.update(tg)
            for s in tg:
                protectors.setdefault(s, []).append(x)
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
        elif ab == "ghost_suicide":
            add(x.seat, tg[0], 6 if x.st.get("ghost_dmg") else 4, "magic", "ghost")       # serangan arwah mendarat di malam yang sama
            suicides.append(x)
            if x.st.get("althea"):
                x.st["althea"]["armed"] = False                                          # buff sekali pakai
        elif ab == "dukun_attack":
            add(x.seat, tg[0], 4, "magic", "dukun")
            if "curse" in it.get("flags", []) and tg[0] not in m.curses:
                m.curses[tg[0]] = {"by": x.seat, "amt": 3 if x.st.get("curse_amt") else 2, "since": N}
                m.tl(f"{L(x.seat)} memasang kutukan pada {L(tg[0])} (aktif mulai malam berikutnya).", "act", [x.seat, tg[0]])
                m.mine(x.seat, f"Kutukan terpasang pada {L(tg[0], role=False)}; mulai malam berikutnya memberi damage tiap malam.", "passive")
            elif "curse" in it.get("flags", []):
                m.mine(x.seat, f"{L(tg[0], role=False)} sudah terkutuk; kutukan tidak bisa ditumpuk.", "passive")
        elif ab == "curse_hold":
            held.update((x.seat, s_) for s_ in tg)
        elif ab == "mass_heal":
            mass.append(x)
            _consume(x, ab, src)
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
        for c in m.players:  # Cassel menghisap 0,1 (0,2 dengan buff) dari semua pemain ber-HP > 0,3 (yang <= 0,3 tidak terpengaruh)
            if c.alive and c.role == "Cassel":
                amt = c.st.get("drain_amt", 1)
                for v in m.alive():
                    if v.seat != c.seat and v.hp > 3:
                        add(c.seat, v.seat, amt, "magic", "cassel")
    for tgt, cu in list(m.curses.items()):                # kutukan Dukun: berjalan sendiri tiap malam kecuali ditahan
        if cu["since"] >= N or not m.p(tgt).alive:
            continue
        by = cu["by"]
        if dream:
            m.tl(f"Kutukan {L(by)} pada {L(tgt)} tidak berjalan malam ini (Malam Mimpi).", "info", [by, tgt])
        elif (by, tgt) in held:
            m.tl(f"{L(by)} menahan kutukannya pada {L(tgt)} malam ini.", "info", [by, tgt])
        else:
            add(by, tgt, cu["amt"], "magic", "curse")
            m.mine(by, f"Kutukanmu pada {L(tgt, role=False)} memberi damage {hp_txt(cu['amt'])} malam ini.", "passive")
        if cu.get("final"):                               # Dukun sudah gugur: ini kesempatan terakhir kutukan, lalu berhenti
            m.curses.pop(tgt, None)
            m.tl(f"Kutukan {L(by)} pada {L(tgt)} berakhir karena Dukunnya sudah gugur.", "info", [by, tgt])

    # 2. Penjaga: blokir seluruh physical damage pada target terlindungi.
    for k in pk:
        if k["kind"] == "physical" and k["tgt"] in protect and k["amt"] > 0:
            pr = ", ".join(L(p.seat) for p in protectors.get(k["tgt"], []))
            m.tl(f"Perlindungan dari {pr} memblokir {TAG_TXT[k['tag']]} {hp_txt(k['amt'])} milik {L(k['src'])} terhadap {L(k['tgt'])}.", "hit",
                 [k["src"], k["tgt"]])
    pk = [k for k in pk if not (k["kind"] == "physical" and k["tgt"] in protect)]
    # Racun & obat pada target sama saling membatalkan.
    for s in {t for _, t in poisons} & {t for _, t in cures}:
        while any(t == s for _, t in poisons) and any(t == s for _, t in cures):
            poisons.remove(next(p for p in poisons if p[1] == s))
            cures.remove(next(c for c in cures if c[1] == s))
            m.tl(f"Racun dan obat pada {L(s)} saling membatalkan.", "hit", [s])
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
            report["died"].update({al["by"]: ["victim"]})
            m.kill(al["by"], ["victim"])
            m.log("Althea menggantikan pengorbanan pertama Victim; Victim tetap hidup.")
            m.tl(f"{L(al['by'])} menggantikan pengorbanan pertama {L(sacrifice.seat)}; Victim tetap hidup.", "death", [al["by"]])
        else:
            sacrifice.st["uses"]["sacrifice"] = sacrifice.st["uses"].get("sacrifice", 1) - 1
            victim_dies = sacrifice
        report["saved"] = saved
        m.log(f"Victim mengorbankan diri. Pemain yang seharusnya gugur diselamatkan: {', '.join(map(str, saved)) or 'tidak ada'}.")
        m.tl(f"{L(sacrifice.seat)} mengorbankan diri. Diselamatkan (HP jadi 0,1): {', '.join(L(s) for s in saved) or 'tidak ada'}.", "heal",
             [sacrifice.seat, *saved])

    # Vampir & Cassel memulihkan HP sebelum menerima damage (sebesar damage aktual yang berhasil dihisap).
    ok_vampir: set[int] = set()
    gains: dict[int, list[tuple[int, int]]] = {}
    for k in pk:
        if k["tag"] in ("drain", "cassel"):
            v, tg_ = m.p(k["src"]), m.p(k["tgt"])
            actual = min(k["amt"], tg_.hp)
            if tg_.alive and v.alive and actual > 0:
                before = v.hp
                v.hp = min(v.max_hp, v.hp + actual)
                k["ok"] = True
                ok_vampir.add(v.seat)
                gains.setdefault(v.seat, []).append((k["tgt"], v.hp - before))
    for seat, lst in gains.items():
        v = m.p(seat)
        total = sum(g for _, g in lst)
        start = v.hp - total
        if v.role == "Cassel":
            m.tl(f"{L(seat)} menyedot energi {len(lst)} pemain dan memulihkan {hp_txt(total)} HP (HP {hp_txt(start)} → {hp_txt(v.hp)}).", "heal", [seat])
            m.mine(seat, f"Isapan energi: kamu menyedot dari {len(lst)} pemain dan pulih {hp_txt(total)} HP (HP-mu {hp_txt(start)} → {hp_txt(v.hp)}).", "passive")
        else:
            for t_, g in lst:
                m.tl(f"{L(seat)} menghisap {L(t_)} dan memulihkan {hp_txt(g)} HP (HP {hp_txt(start)} → {hp_txt(start + g)}).", "heal", [seat, t_])
                start += g
            m.mine(seat, f"Penghisapan berhasil: HP-mu {hp_txt(v.hp - total)} → {hp_txt(v.hp)}.", "passive")
    vampir_fail = []
    if not dream:
        for v in m.alive():
            if v.role == "Vampir" and v.seat not in ok_vampir:
                before = v.hp
                v.hp -= 1
                m.tl(f"{L(v.seat)} gagal menghisap dan kehilangan 0,1 HP (HP {hp_txt(before)} → {hp_txt(max(0, v.hp))}).", "hit", [v.seat])
                m.mine(v.seat, f"Penghisapan gagal: kamu kehilangan 0,1 HP (HP-mu {hp_txt(before)} → {hp_txt(max(0, v.hp))}).", "passive")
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
    for tgt, pre_hp in pre.items():
        parts = []
        for k in pk:
            if k["tgt"] != tgt or k["src"] is None:
                continue
            what = TAG_TXT[k["tag"]]
            parts.append(f"{what} dari {L(k['src'])}" + ("" if k["kind"] == "true" else f" {hp_txt(k['amt'])}"))
        if parts:
            m.tl(f"{L(tgt)} terkena {'; '.join(parts)} (HP {hp_txt(pre_hp)} → {hp_txt(max(0, m.p(tgt).hp))}"
                 + (", true damage" if tgt in true_t else "") + ").", "hit", [tgt, *{k["src"] for k in pk if k["tgt"] == tgt and k["src"] is not None}])
    dead_now: dict[int, list[str]] = {}
    for tgt in pre:
        x = m.p(tgt)
        if tgt in true_t or x.hp <= 0:
            if x.st.get("immune"):                        # Survivor (pasif) / berkah Althea: lolos dari kematian malam
                x.st["immune"] -= 1
                x.hp = max(x.hp, 1)
                m.note(tgt, "Kamu diserang! Waspadalah!", "warn")
                m.mine(tgt, "Kamu diserang saat malam dan lolos dari kematian (imunitas terpakai).", "passive")
                for a_seat in sorted({k["src"] for k in pk if k["tgt"] == tgt and k["src"] is not None}):
                    m.note(a_seat, "Penyerangan gagal!", "warn")
                m.tl(f"{L(tgt)} lolos dari kematian berkat imunitas malam (HP tersisa 0,1).", "heal", [tgt])
                continue
            dead_now[tgt] = [TAG_CAUSE[k["tag"]] for k in pk if k["tgt"] == tgt]
    for s in vampir_fail:
        dead_now.setdefault(s, []).append(TAG_CAUSE["vampir_fail"])
    if victim_dies is not None:
        dead_now.setdefault(victim_dies.seat, []).append(TAG_CAUSE["victim"])
    for x in suicides:
        dead_now.setdefault(x.seat, []).append("suicide")                                # gugur dan menjadi arwah (Althea-nya ikut gugur lewat kill)
    for x in transfers:
        dead_now.setdefault(x.seat, []).append("phys")
        x.st["transferred"] = True
    cover = {x.seat: m.p(x.st["shadow_host"]).role for x in transfers}      # role tubuh yang diambil alih (tampil di publik)
    for s, cs in dead_now.items():
        for d in m.kill(s, cs, cover_role=cover.get(s)):
            report["died"].setdefault(d, m.p(d).st.get("death_causes", cs))
    for x in suicides:
        m.note(x.seat, "Kamu bunuh diri dan langsung berubah ke wujud arwah; serangan arwahmu mendarat malam ini. Mulai malam berikutnya "
                       "kamu menyerang dari alam baka seperti biasa.", "result")
    for x in transfers:   # Tim Jahat tetap melihat Bayangan sebagai sekutu dan tahu ke tubuh siapa ia berpindah
        host = x.st["shadow_host"]
        if m.evil_known:
            for e in m.players:
                if e.faction == EVIL and e.seat != x.seat:
                    m.note(e.seat, f"Bayangan (pemain {x.seat}) berpindah ke tubuh pemain {host}; keduanya gugur.", "result")

    # 5. Healing (hanya untuk yang selamat dari fase damage).
    healed: set[int] = set()
    for x, s in heals:
        tg_ = m.p(s)
        amt = rng.randint(x.st.get("heal_min", 2), 7)
        if tg_.alive:
            before = tg_.hp
            tg_.hp = min(tg_.max_hp, tg_.hp + amt)
            healed.add(x.seat)
            m.note(x.seat, f"Kamu menyembuhkan pemain {s} sebesar {hp_txt(amt)} HP.", "result")
            m.tl(f"{L(x.seat)} menyembuhkan {L(s)} sebanyak {hp_txt(amt)} HP (HP {hp_txt(before)} → {hp_txt(tg_.hp)}).", "heal", [x.seat, s])
            m.mine(x.seat, f"Hasil perawatan: {L(s, role=False)} pulih {hp_txt(amt)} HP" + (
                f" (HP-mu {hp_txt(before)} → {hp_txt(tg_.hp)})." if s == x.seat else "."), "passive")
        else:
            m.tl(f"{L(x.seat)} menyembuhkan {L(s)} tetapi terlambat: ia sudah gugur.", "heal", [x.seat, s])
    for s, n in Counter(t for _, t in cures).items():
        if m.p(s).alive:
            before = m.p(s).hp
            m.p(s).hp = min(m.p(s).max_hp, m.p(s).hp + 10 * n)
            m.tl(f"Obat memulihkan {L(s)} sebanyak {hp_txt(m.p(s).hp - before)} HP (HP {hp_txt(before)} → {hp_txt(m.p(s).hp)}).", "heal", [s])
    for c in mass:                       # Pemulihan Massal Cassel: pemain hidup lain -> HP maksimal; Cassel +0,1 per pemain tereliminasi
        gone = sum(1 for y in m.players if not y.alive)
        full = 0
        for y in m.alive():
            if y.seat != c.seat and y.hp < y.max_hp:
                before = y.hp
                y.hp = y.max_hp
                full += 1
                m.note(y.seat, f"Sebuah kekuatan memulihkan HP-mu hingga maksimal (HP {hp_txt(before)} → {hp_txt(y.hp)}).", "result")
                m.tl(f"{L(y.seat)} dipulihkan ke HP maksimal oleh Pemulihan Massal (HP {hp_txt(before)} → {hp_txt(y.hp)}).", "heal", [c.seat, y.seat])
        start = c.hp
        if c.alive:
            c.hp = min(c.max_hp, c.hp + gone)
        gain = c.hp - start if c.alive else 0
        m.tl(f"{L(c.seat)} memakai Pemulihan Massal: {full} pemain pulih ke HP maksimal; ia sendiri pulih {hp_txt(gain)} HP "
             f"({gone} pemain tereliminasi × 0,1; HP {hp_txt(start)} → {hp_txt(max(0, c.hp))}).", "heal", [c.seat])
        m.mine(c.seat, f"Pemulihan Massal terpakai: {full} pemain pulih ke HP maksimal, dan kamu pulih {hp_txt(gain)} HP "
                       f"(HP-mu {hp_txt(start)} → {hp_txt(max(0, c.hp))}).", "passive")
    for d in m.players:
        if d.alive and d.role == "Dokter" and d.seat not in healed:
            d.st["heal_min"] = min(7, d.st["heal_min"] + 1)
            m.tl(f"Kemampuan {L(d.seat)} meningkat: perawatan berikutnya minimal {hp_txt(d.st['heal_min'])} HP.", "info", [d.seat])
            m.mine(d.seat, f"Perawatanmu meningkat: minimal {hp_txt(d.st['heal_min'])} HP pada perawatan berikutnya.", "passive")

    # 6. Pantulan Thorn (dihitung per penyerang). Thorn yang sudah gugur sebelum malam ini tidak memantulkan apa pun
    #    (ia tidak ada di `pre`); Thorn yang gugur malam ini tetap memantulkan damage yang membunuhnya.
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
        before = a.hp
        a.hp -= amt
        m.tl(f"Duri memantulkan {hp_txt(amt)} damage ke {L(a_seat)} (HP {hp_txt(before)} → {hp_txt(max(0, a.hp))}).", "hit", [a_seat])
        if a.hp <= 0:
            if a.st.get("immune"):
                a.st["immune"] -= 1
                a.hp = 1
                m.note(a_seat, "Kamu diserang! Waspadalah!", "warn")
                m.tl(f"{L(a_seat)} lolos dari kematian berkat imunitas malam (HP tersisa 0,1).", "heal", [a_seat])
                continue
            own = [TAG_CAUSE[k["tag"]] for k in pk if k["tgt"] == a_seat and k["amt"] > 0]
            for d in m.kill(a_seat, own + ["thorn"]):
                report["died"].setdefault(d, m.p(d).st.get("death_causes", ["thorn"]))
    for x in m.players:
        if x.alive and x.hp < 0:
            x.hp = 0

    # 7. Pemburu salah sasaran, Trait, Vampir.
    for x, s in shots:
        if x.alive and s in report["died"] and m.p(s).faction == GOOD and m.p(s).alive is False:
            own = [TAG_CAUSE[k["tag"]] for k in pk if k["tgt"] == x.seat and k["amt"] > 0]
            for d in m.kill(x.seat, own + ["hunter"]):
                report["died"].setdefault(d, m.p(d).st.get("death_causes", ["hunter"]))
    for k in pk:
        if k["tag"] == "trait" and k["tgt"] in dead_now:
            tr = m.p(k["src"])
            tr.st["kills"] += 1
            tr.revealed = True
            m.log(f"Pemain {k['tgt']} ({m.p(k['tgt']).role}) tewas oleh true damage. Pelakunya terungkap: pemain {tr.seat} adalah Trait.")
            m.tl(f"{L(tr.seat)} terungkap sebagai Trait setelah membunuh {L(k['tgt'])}.", "info", [tr.seat, k["tgt"]])
        if k["tag"] == "drain" and k["ok"] and k["tgt"] in dead_now:
            m.p(k["src"]).st["drain_kills"] += 1
            m.tl(f"{L(k['src'])} membunuh dengan penghisapan ({m.p(k['src']).st['drain_kills']}/2).", "info", [k["src"]])
    for s in report["died"]:
        line = m.death_line(s)
        if m.p(s).st.get("cover_role"):
            line += f" (role asli: {m.p(s).role})"
        m.tl(line, "death", [s])

    # 8. Soulweaver menghidupkan kembali.
    for actor, tg in (soul or {}).items():
        a, n_ok = m.p(actor), 0
        for s in tg:
            x = m.p(s)
            if not x.alive:
                x.alive, x.hp = True, 1
                x.st.pop("death_causes", None)
                m.resume_curses(s)
                n_ok += 1
                report.setdefault("revived", []).append(s)
                m.tl(f"{L(actor)} membangkitkan {L(s)} (HP 0 → 0,1).", "revive", [actor, s])
                m.mine(actor, f"Kamu membangkitkan {L(s, role=False)}.")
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
            m.resume_curses(s)
            report.setdefault("revived", []).append(s)
            m.tl(f"{L(s)} dibangkitkan (HP 0 → 0,1).", "revive", [s])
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
            if prev == "Dukun":
                m.end_curses(s)                                   # Dukun berhenti menjadi Dukun: kutukannya berlaku sekali lagi lalu berhenti
            m.note(s, f"Kamu direkrut Myth (pemain {myth.seat}) dan kini adalah Legend. Skill lamamu hilang; kamu membunuh 1 pemain tiap malam.", "result")
            m.note(myth.seat, f"Rekrutmen berhasil: pemain {s} ({prev}) kini Legend.", "result")
            m.tl(f"{L(myth.seat)} merekrut {m.lab(s, role=False)} ({prev}) menjadi Legend.", "info", [myth.seat, s])
            m.mine(myth.seat, f"Rekrutmen berhasil: {L(s, role=False)} kini Legend.")
            myth_team_share(m, myth, tg_)                         # seluruh tim Myth langsung saling mengenal
            althea_share_new_legend(m, tg_)
    # Hasil informasi.
    for x, targets in visits:
        for s in targets:
            if s in report["died"]:
                killers = sorted({k["src"] for k in pk if k["tgt"] == s and k["src"] is not None and k["amt"] > 0})
                txt = ", ".join(f"pemain {a} ({m.p(a).role})" for a in killers) or "tidak diketahui"
                m.note(x.seat, f"Pengintaian: pemain {s} terbunuh malam ini. Pelaku: {txt}.", "result")
                m.tl(f"Hasil pengintaian {L(x.seat)}: {L(s)} terbunuh oleh {txt}.", "info", [x.seat, s])
            else:
                m.note(x.seat, f"Pengintaian: pemain {s} tidak terbunuh malam ini.", "result")
                m.tl(f"Hasil pengintaian {L(x.seat)}: {L(s)} tidak terbunuh malam ini.", "info", [x.seat, s])
    for x in detect_users:
        lst = [s for s in active_seats if s != x.seat]
        x.st["detect_list"] = lst
        x.st["detect_actions"] = {s: actions_by_seat[s] for s in lst}
        m.note(x.seat, "Deteksi: pemain yang beraksi malam ini: " + (", ".join(map(str, lst)) or "tidak ada") + ". Pilih satu untuk diketahui aksinya.", "result")
        m.tl(f"Deteksi {L(x.seat)}: pemain beraksi malam ini = {', '.join(L(s) for s in lst) or 'tidak ada'}.", "info", [x.seat, *lst])
    report["active"] = active_seats
    return report


def preview_deaths(m: Match) -> list[int]:
    c = copy.deepcopy(m)
    rep = resolve_night(c, revive=[])
    return sorted(rep["died"])


def morning(m: Match) -> None:
    """Efek pagi: regenerasi, ramuan jadi, pengungkapan Impostor, informasi tim jahat setelah malam pertama."""
    for x in m.alive():
        reg = x.st.get("regen", 0) if x.role in ("Warga Desa Pria", "Awakening") else 0
        if reg and x.hp < x.max_hp:
            before = x.hp
            x.hp = min(x.max_hp, x.hp + reg)
            m.tl(f"{m.lab(x.seat)} beregenerasi {hp_txt(x.hp - before)} HP (HP {hp_txt(before)} → {hp_txt(x.hp)}).", "heal", [x.seat])
            m.mine(x.seat, f"Regenerasi pagi: HP-mu {hp_txt(before)} → {hp_txt(x.hp)}.", "passive")
    for x in m.players:   # ramuan yang diracik malam ini baru siap dipakai mulai malam berikutnya
        brew = x.st.get("brew")
        if x.role == "Penyihir" and brew and (brew["poison"] or brew["cure"]):
            for k in ("poison", "cure"):
                x.st["potions"][k] += brew[k]
                brew[k] = 0
            if x.alive:
                p = x.st["potions"]
                m.note(x.seat, f"Ramuan selesai diracik. Stok sekarang: racun {p['poison']}, obat {p['cure']}.", "result")
                m.mine(x.seat, f"Ramuan selesai diracik dan siap dipakai malam ini (stok: racun {p['poison']}, obat {p['cure']}).", "passive")
    for x in m.players:
        if x.st.pop("reveal_next", False):
            x.revealed = True
            m.log(f"Identitas terungkap: pemain {x.seat} ({x.name}) adalah Impostor.")
            m.tl(f"{m.lab(x.seat)} terungkap sebagai Impostor.", "info", [x.seat])
    if m.night_no == 1:
        evil = [x for x in m.players if x.faction == EVIL]
        m.evil_known = True
        # Mata-mata penyusup: tampil bagi Tim Jahat sebagai rekan dengan role Tim Jahat PALSU (berbeda dari role asli ketiga anggota Tim Jahat).
        spy = next((x for x in m.players if x.role == "Mata-mata"), None)
        fake = None
        if spy is not None and spy.alive and not m.sorc_pending_spy:
            taken = {x.orig_role for x in m.players if ROLE_BY_NAME[x.orig_role].faction == EVIL}
            pool = [r.name for r in ROLES if r.faction == EVIL and r.name not in taken]
            if pool:
                fake = random.Random(f"{m.seed}:spyfake").choice(sorted(pool))
                m.spy_fake[spy.seat] = fake
        for e in evil:
            # Roster dibekukan: bila rekan kelak direkrut Myth, tampilan rekan tidak berubah (tidak membocorkan perekrutan).
            m.evil_mates[e.seat] = {o.seat for o in evil if o.seat != e.seat}
            for o in evil:
                if o.seat != e.seat:
                    m.knowledge[e.seat][o.seat] = o.role
            others = [f"pemain {o.seat} ({o.role})" for o in evil if o.seat != e.seat]
            if fake is not None:
                m.evil_mates[e.seat].add(spy.seat)
                m.knowledge[e.seat][spy.seat] = fake
                others.append(f"pemain {spy.seat} ({fake})")
            m.note(e.seat, f"Rekan Tim Jahat: {', '.join(others)}.", "result")
            for line in m.sorc_night1:
                if e.role != "Sorcerer":
                    m.note(e.seat, line, "result")
                    mm = re.search(r"pemain (\d+) adalah ([\w\- ]+)\.", line)
                    if mm:
                        m.knowledge[e.seat][int(mm.group(1))] = mm.group(2)
            if m.sorc_pending_spy:
                m.note(e.seat, "Sorcerer mengungkap Mata-mata malam tadi; kini boleh diserang.", "result")
        if fake is not None:
            m.tl(f"Tim Jahat saling mengenal. {m.lab(spy.seat)} tampil bagi mereka sebagai rekan palsu dengan role {fake}.", "info", [spy.seat])
        else:
            m.tl("Tim Jahat saling mengenal: " + ", ".join(m.lab(x.seat) for x in evil) + ".", "info", [x.seat for x in evil])
        for a in m.players:   # Althea yang menempel pada anggota Tim Jahat / tim Myth terlihat oleh timnya
            if a.role == "Althea" and a.alive and a.st.get("host"):
                althea_share(m, a)

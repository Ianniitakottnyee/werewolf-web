"""Definisi kemampuan malam: prompt (slot) per pemain, validasi pengiriman, kemampuan instan, Althea."""
from __future__ import annotations

from .core import EVIL, GOOD, NEUTRAL, Match, P, fl

ROLE_ABS = {
    "Warga Desa Pria": ["detect"], "Penjaga": ["protect"], "Penerawang": ["divine"],
    "Penyihir": ["potion_make", "potion_make2", "poison_use", "cure_use"], "Pemburu": ["shoot"], "Dokter": ["heal"],
    "Mata-mata": ["visit"], "Victim": ["sacrifice"], "Dream Maker": ["dream"],
    "Werewolf": ["claw"], "Sorcerer": ["sorc_attack", "sorc_divine"], "Greed": ["greed_attack"], "Ghost": ["ghost_attack", "ghost_suicide"],
    "Dukun": ["dukun_attack", "curse_hold"], "Penghasut": ["release"], "Bayangan": ["shadow_attach", "shadow_transfer"],
    "Vampir": ["drain"], "Myth": ["recruit"], "Legend": ["legend_kill"], "Althea": ["attach", "althea_activate"],
    "Trait": ["trait_kill", "trait_inspect"], "Cassel": ["mass_heal"],
}
INSTANT = {"divine", "sorc_divine", "trait_inspect", "potion_make", "potion_make2", "attach", "althea_activate", "shadow_attach"}
INHERIT_NIGHT = {"detect", "protect", "divine", "potion_once", "shoot", "heal", "visit", "sacrifice", "dream"}
ACTIVE_BUFF = {"Warga Desa Wanita", "Penjaga", "Penerawang", "Penyihir", "Pemburu", "Dokter", "Mata-mata", "Victim", "Hakim",
               "Dream Maker", "Soulweaver", "Awakening", "Werewolf", "Sorcerer", "Penghasut", "Vampir", "Myth", "Legend", "Ghost"}
DMG_NAME = {"claw": "0,8 physical", "sorc_attack": "1 magic", "dukun_attack": "0,4 magic", "legend_kill": "1 physical"}
# Aksi yang dipilih dengan MENEKAN FOTO pemain di layar (peran pembunuh + pengintaian Mata-mata). Bagi Tim Jahat tiap aksi ini
# tampil sebagai tanda penyerang di foto target (views.night_marks); pengintaian Mata-mata sengaja tampil sama.
TAP_ABS = {"claw", "sorc_attack", "greed_attack", "ghost_attack", "ghost_suicide", "dukun_attack", "release", "legend_kill", "drain", "trait_kill", "shoot",
           "visit"}
MARK_ABS = {"claw", "sorc_attack", "greed_attack", "ghost_attack", "ghost_suicide", "dukun_attack", "release", "visit"}


def S(id_, title, desc, targets=(), mn=0, mx=0, kind="pick", options=None, flags=None) -> dict:
    return {"id": id_, "kind": kind, "title": title, "desc": desc, "targets": list(targets), "min": mn, "max": mx,
            "options": options or [], "flags": flags or [], "group": "night", "tap": False}


def armed(p: P) -> bool:
    return bool(p.st.get("althea", {}).get("armed"))


def allies_of(m: Match, p: P) -> set[int]:
    """Kursi yang dianggap sekutu oleh anggota Tim Jahat `p`: roster pagi-1 yang dibekukan (termasuk Mata-mata penyusup dan
    Althea yang menempel pada Tim Jahat). Kosong sebelum roster terbentuk (malam 1)."""
    return set(m.evil_mates.get(p.seat, ())) if p.faction == EVIL else set()


def known_althea(m: Match, p: P) -> set[int]:
    """Althea (hidup) yang menempel pada tim `p` dan role-nya diketahui `p` (Tim Baik tidak berbagi pengetahuan, jadi hanya tim Myth / jahat)."""
    return {a.seat for a in m.players if a.role == "Althea" and a.alive and a.st.get("host") and m.knowledge[p.seat].get(a.seat) == "Althea"}


def attack_targets(m: Match, p: P) -> list[int]:
    """Target serangan sah. Tim jahat tidak menyerang sekutunya sejak malam 2 (roster yang dibekukan pagi 1, termasuk Mata-mata
    penyusup dan Althea tim). Malam 1 semua bisa diserang, termasuk Mata-mata (belum ada perisai)."""
    allies = allies_of(m, p)
    out = []
    for x in m.alive():
        if x.seat == p.seat:
            continue
        if p.faction == EVIL and m.night_no >= 2 and (x.seat in allies or (p.seat not in m.evil_mates and x.faction == EVIL)):
            continue
        out.append(x.seat)
    return out


def recruit_available(p: P, night_no: int) -> int:
    unlocked = (night_no >= 1) + (night_no >= 3) + p.st.get("extra_recruit", 0)
    return min(p.st["uses"].get("recruit", 0), max(0, unlocked - p.st.get("recruit_used", 0)))


def _uses(p: P, ab: str, src: str) -> int:
    if src == "inh":
        return p.st.get("inherit", {}).get(ab, 0)
    if src == "old":
        return 1 if p.st.get("old_armed") else 0
    return p.st["uses"].get(ab, 0)


def ability_slot(m: Match, p: P, ab: str, src: str = "") -> dict | None:
    sx = f"@{src}" if src else ""
    N = m.night_no
    all_ = [x.seat for x in m.alive()]
    oth = [s for s in all_ if s != p.seat]
    arm = armed(p) and src in ("", "inh") and p.role not in ("Hakim", "Victim")
    two = " (buff Althea aktif: boleh 2 target, sekali pakai)" if arm else ""
    mx = 2 if arm else 1
    if ab == "detect" and _uses(p, ab, src) > 0:
        return S("detect" + sx, "Deteksi Aktivitas", "Gunakan malam ini? Kamu akan tahu siapa saja yang beraksi malam ini, lalu memilih satu untuk diketahui aksinya.", kind="confirm")
    if ab == "protect":
        return S("protect" + sx, "Perlindungan", "Lindungi pemain dari physical damage malam ini." + two, all_, 1, mx)
    if ab == "divine":
        return S("divine" + sx, "Penerawangan", "Ketahui role asli pemain." + two, oth, 1, mx)
    if ab == "potion_make":
        return S("potion_make", "Buat Ramuan", "Buat satu ramuan. Ramuan baru siap dipakai mulai malam berikutnya. Stok: racun %d, obat %d." % (
            p.st["potions"]["poison"], p.st["potions"]["cure"]), kind="choice", options=[
            {"value": "poison", "label": "Racun (2 magic damage)"}, {"value": "cure", "label": "Obat (pulihkan 1 HP)"}])
    if ab == "potion_make2" and arm:
        return S("potion_make2", "Ramuan Kedua (buff Althea)", "Buat satu ramuan tambahan (sekali pakai). Siap dipakai mulai malam berikutnya.", kind="choice", options=[
            {"value": "poison", "label": "Racun (2 magic damage)"}, {"value": "cure", "label": "Obat (pulihkan 1 HP)"}])
    if ab == "poison_use" and p.st["potions"]["poison"] > 0:
        return S("poison_use", "Pakai Racun", "Tiap target menerima 1 racun (2 magic damage). Stok: %d." % p.st["potions"]["poison"],
                 oth, 1, p.st["potions"]["poison"])
    if ab == "cure_use" and p.st["potions"]["cure"] > 0:
        return S("cure_use", "Pakai Obat", "Tiap target dipulihkan 1 HP (batal jika kena racun). Stok: %d." % p.st["potions"]["cure"],
                 all_, 1, p.st["potions"]["cure"])
    if ab == "potion_once" and _uses(p, ab, src) > 0:
        return S("potion_once" + sx, "Ramuan Warisan", "Pakai satu ramuan langsung pada satu target.", all_, 1, 1, kind="choice", options=[
            {"value": "poison", "label": "Racun (2 magic damage)", "needs_target": True},
            {"value": "cure", "label": "Obat (pulihkan 1 HP)", "needs_target": True}])
    if ab == "shoot":
        return S("shoot" + sx, "Tembakan", "True damage. Target jahat/netral: mati, kamu selamat. Target baik: kamu dan target mati." + two, oth, 1, mx)
    if ab == "heal":
        return S("heal" + sx, "Perawatan", "Sembuhkan pemain sebesar acak %s–0,7 HP.%s" % (str(fl(p.st.get("heal_min", 2))).replace(".", ","), two), all_, 1, mx)
    if ab == "visit":
        return S("visit" + sx, "Pengintaian", "Kunjungi pemain; jika ia terbunuh malam ini kamu tahu pelakunya." + two, oth, 1, mx)
    if ab == "sacrifice" and _uses(p, ab, src) > 0:
        return S("sacrifice" + sx, "Pengorbanan", "Selamatkan semua yang seharusnya mati malam ini. Kamu sendiri mati.", kind="confirm")
    if ab == "dream" and _uses(p, ab, src) > 0:
        return S("dream" + sx, "Malam Mimpi", "Batalkan semua kemampuan non-informasi malam ini.", kind="confirm")
    # ---------------- Tim jahat ----------------
    tg = attack_targets(m, p)
    if ab == "claw":
        if armed(p):
            return S("claw", "Cakaran", "Physical damage ke satu target.", tg, 1, 1, kind="choice", options=[
                {"value": "normal", "label": "Biasa (0,8)", "needs_target": True},
                {"value": "boost", "label": "Diperkuat Althea (1,6, sekali)", "needs_target": True}])
        return S("claw", "Cakaran", "0,8 physical damage ke satu target.", tg, 1, 1)
    if ab == "sorc_attack":
        return S("sorc_attack", "Serangan Sihir", "1 magic damage ke satu target.", tg, 1, 1)
    if ab == "sorc_divine":
        return S("sorc_divine", "Ramalan", "Ketahui role pemain. Hasil langsung terlihat." + two, oth, 1, mx)
    if ab == "greed_attack":
        d = 3 + 2 * (N - 1) + p.st.get("bonus", 0)
        return S("greed_attack", "Serakah", "%s physical damage ke satu target." % str(fl(d)).replace(".", ","), tg, 1, 1)
    if ab == "ghost_attack" and not p.alive:
        return S("ghost_attack", "Serangan Arwah", "%s magic damage ke satu pemain." % ("0,6" if p.st.get("ghost_dmg") else "0,4"), tg, 1, 1)
    if ab == "ghost_suicide" and p.alive and armed(p):
        return S("ghost_suicide", "Bunuh Diri → Wujud Arwah",
                 "Buff Althea, sekali pakai: kamu gugur malam ini juga dan langsung berubah ke wujud arwah untuk menyerang satu pemain "
                 "(%s magic damage, mendarat malam ini). Althea yang menempel padamu ikut gugur, tetapi buffnya tetap berlaku pada arwahmu. "
                 "Dibatalkan oleh Malam Mimpi." % ("0,6" if p.st.get("ghost_dmg") else "0,4"), tg, 1, 1)
    if ab == "dukun_attack":
        amt = "0,3" if p.st.get("curse_amt") else "0,2"
        return S("dukun_attack", "Serangan Dukun",
                 "0,4 magic damage ke satu target. Opsional: pasang kutukan agar target kehilangan %s HP tiap malam berikutnya sampai ia gugur "
                 "(satu kutukan per target). Kutukan yang sudah terpasang berjalan sendiri; tahan lewat aksi \"Kutukan Aktif\"." % amt,
                 tg, 1, 1, flags=[{"key": "curse", "label": "Pasang kutukan pada target ini (−%s HP tiap malam berikutnya)" % amt,
                                   "available": True}])
    if ab == "curse_hold":
        cursed = sorted(t_ for t_, cu in m.curses.items() if cu["by"] == p.seat and m.p(t_).alive)
        if cursed:
            return S("curse_hold", "Kutukan Aktif",
                     "Kutukanmu berjalan otomatis tiap malam. Pilih korban yang kutukannya DITAHAN malam ini (tidak memberi damage dan tidak "
                     "memantul ke kamu). Lewati = semua kutukan tetap berjalan.", cursed, 1, len(cursed))
    if ab == "release" and p.st.get("stored", 0) > 0:
        return S("release", "Lepas Damage Tersimpan", "Seluruh %d physical damage tersimpan ke satu target (kelebihan hangus)." % p.st["stored"], tg, 1, 1)
    if ab == "shadow_attach" and not p.st.get("shadow_host") and _uses(p, "attach", "") > 0:
        return S("shadow_attach", "Menempel", "Tempel pada satu pemain hidup. Tidak bisa pindah target.", oth, 1, 1)
    if ab == "shadow_transfer" and p.st.get("shadow_host") and not p.st.get("transferred"):
        h = m.p(p.st["shadow_host"])
        if h.alive and (N > p.st.get("shadow_since", N) or p.st.get("fast_transfer")):
            return S("shadow_transfer", "Berpindah", "Ambil alih tubuh pemain %d: ia mati karena true damage dan kamu ikut gugur." % h.seat, kind="confirm")
    # ---------------- Netral ----------------
    if ab == "drain":
        if armed(p):
            return S("drain", "Penghisapan", "Magic damage ke satu target; HP-mu pulih sebesar yang berhasil dihisap.", oth, 1, 1, kind="choice", options=[
                {"value": "normal", "label": "Biasa (0,3)", "needs_target": True},
                {"value": "boost", "label": "Diperkuat Althea (0,6, sekali)", "needs_target": True}])
        return S("drain", "Penghisapan", "0,3 magic damage ke satu target; HP-mu pulih sebesar yang berhasil dihisap.", oth, 1, 1)
    if ab == "recruit" and recruit_available(p, N) > 0:
        return S("recruit", "Rekrut Legend", "Ubah satu pemain menjadi Legend (skill lama hilang). Sisa kesempatan: %d." % recruit_available(p, N),
                 [s for s in oth if m.p(s).role != "Legend" and s not in known_althea(m, p)], 1, 1)
    if ab == "legend_kill":
        return S("legend_kill", "Bunuh", "1 physical damage ke satu pemain.", [s for s in oth if s not in known_althea(m, p)], 1, 1)
    if ab == "attach" and not p.st.get("host") and _uses(p, "attach", "") > 0:
        return S("attach", "Menempel", "Tempel pada satu pemain hidup (bukan Althea). Host mendapat +1 vote dan buff khusus role.",
                 [s for s in oth if m.p(s).role != "Althea"], 1, 1)
    if ab == "althea_activate" and p.st.get("host") and _uses(p, "activate", "") > 0:
        h = m.p(p.st["host"])
        al = h.st.get("althea")
        if h.alive and al and al["active_kind"] and not al["activated"]:
            return S("althea_activate", "Aktifkan Buff Host", "Aktifkan buff aktif untuk %s (pemain %d). Setelah aktif, host bebas memakainya." % (h.role, h.seat), kind="confirm")
    if ab == "mass_heal" and _uses(p, ab, src) > 0:
        return S("mass_heal" + sx, "Pemulihan Massal",
                 "Skill sekali pakai: semua pemain lain yang masih hidup pulih ke HP maksimalnya, dan kamu pulih 0,1 HP per pemain yang sudah "
                 "tereliminasi. Dibatalkan oleh Malam Mimpi.", kind="confirm")
    if ab == "trait_kill" and p.st["uses"].get("kill", 0) > 0:
        return S("trait_kill", "Pembunuhan Murni", "True damage ke satu pemain (sekali seumur game). Role Traitmu terungkap jika berhasil. "
                 "Survivor tidak bisa kamu bunuh.", [s for s in oth if m.p(s).role != "Survivor"], 1, 1)
    if ab == "trait_inspect" and p.st["uses"].get("inspect", 0) > 0:
        return S("trait_inspect", "Investigasi", "Ketahui faksi dan role satu pemain (sekali).", oth, 1, 1)
    return None


def night_slots(m: Match, p: P) -> list[dict]:
    if p.role == "Ghost" and not p.alive:
        s = ability_slot(m, p, "ghost_attack")
        return [s] if s else []
    if not p.alive:
        return []
    out = [s for ab in ROLE_ABS.get(p.role, []) if (s := ability_slot(m, p, ab))]
    if p.role == "Awakening":
        out += [s for ab, n in p.st["inherit"].items() if n > 0 and ab in INHERIT_NIGHT and (s := ability_slot(m, p, ab, "inh"))]
    if p.role == "Legend" and p.st.get("old_armed"):
        base = p.st.get("converted_from")
        out += [s for ab in ROLE_ABS.get(base, []) if ab in INHERIT_NIGHT and (s := ability_slot(m, p, ab, "old"))]
    for s in out:
        s["tap"] = s["id"].split("@")[0] in TAP_ABS      # dipilih dengan menekan foto pemain
    return out


def soul_slot(m: Match, p: P, dead_seats: list[int]) -> dict | None:
    for src in ("", "inh"):
        n = _uses(p, "revive", src)
        if p.alive and (p.role == "Soulweaver" and src == "" or p.role == "Awakening" and src == "inh") and n > 0 and dead_seats:
            return S("revive" + ("@inh" if src else ""), "Kebangkitan", "Hidupkan pemain mati dengan HP 0,1 (hingga %d)." % n, dead_seats, 1, n)
    return None


# ---------------------------------------------------------------- pengiriman
def slot_status(m: Match, p: P, s: dict) -> dict:
    it = m.intents.get(p.seat, {}).get(s["id"])
    res = m.instant.get((p.seat, s["id"]))
    if it is None:
        if s["id"].endswith("@inh") and any(k.endswith("@inh") and not v.get("skip") for k, v in m.intents.get(p.seat, {}).items()):
            return {"status": "locked", "chosen": None, "result": "Hanya satu skill warisan yang bisa dipakai per malam."}
        return {"status": "open", "chosen": None, "result": res}
    if it.get("skip"):
        return {"status": "submitted", "chosen": {"option": None, "targets": [], "flags": []}, "result": "Dilewati."}
    st = "locked" if s["id"].split("@")[0] in INSTANT else "submitted"
    return {"status": st, "chosen": {"option": it.get("option"), "targets": it.get("targets", []), "flags": it.get("flags", [])}, "result": res}


def submit_night(m: Match, p: P, sid: str, payload: dict, slots: list[dict] | None = None) -> str | None:
    """Validasi dan simpan aksi malam. Mengembalikan teks hasil instan (atau None). Melempar ValueError bila tidak sah."""
    slots = slots if slots is not None else night_slots(m, p)
    s = next((x for x in slots if x["id"] == sid), None)
    if s is None:
        raise ValueError("Aksi ini tidak tersedia.")
    cur = m.intents.get(p.seat, {}).get(sid)
    if cur is not None and sid.split("@")[0] in INSTANT:
        raise ValueError("Aksi ini sudah dipakai dan tidak bisa diubah.")
    if payload.get("skip"):
        m.intents.setdefault(p.seat, {})[sid] = {"skip": True}
        return None
    targets = [int(x) for x in payload.get("targets") or []]
    option = payload.get("option")
    flags = [f for f in payload.get("flags") or [] if f in {x["key"] for x in s["flags"]}]
    if len(set(targets)) != len(targets) or any(x not in s["targets"] for x in targets):
        raise ValueError("Target tidak valid.")
    if s["kind"] == "pick" and not (s["min"] <= len(targets) <= s["max"]):
        raise ValueError(f"Pilih {s['min']} sampai {s['max']} pemain.")
    if s["kind"] == "choice":
        opt = next((o for o in s["options"] if o["value"] == option), None)
        if opt is None:
            raise ValueError("Pilihan tidak valid.")
        if opt.get("needs_target") and not (1 <= len(targets) <= max(1, s["max"])):
            raise ValueError("Pilih target.")
        if not opt.get("needs_target"):
            targets = []
    if s["kind"] == "confirm":
        targets = []
    ab, _, src = sid.partition("@")
    if src == "inh" and any(k.endswith("@inh") and k != sid and not v.get("skip") for k, v in m.intents.get(p.seat, {}).items()):
        raise ValueError("Hanya satu skill warisan yang bisa dipakai per malam.")
    intent = {"option": option, "targets": targets, "flags": flags}
    m.intents.setdefault(p.seat, {})[sid] = intent
    return run_instant(m, p, ab, src, intent) if ab in INSTANT else None


def expose_spy(m: Match, spy: P) -> None:
    """Mata-mata terungkap bagi seluruh Tim Jahat: berhenti tampil sebagai rekan palsu dan kini boleh diserang."""
    fake = m.spy_fake.pop(spy.seat, None)
    for mates in m.evil_mates.values():
        mates.discard(spy.seat)
    for e in m.players:
        if e.faction == EVIL:
            m.knowledge[e.seat][spy.seat] = "Mata-mata"
            if e.alive:
                m.note(e.seat, f"Mata-mata terungkap: pemain {spy.seat}" + (f" (tadinya tampil sebagai {fake})" if fake else "") + ". Kini boleh diserang.", "result")
    if fake and spy.alive:
        m.note(spy.seat, "Penyamaranmu terbongkar: Sorcerer mengungkap identitasmu kepada Tim Jahat.", "warn")
    m.tl(f"Mata-mata {m.lab(spy.seat, role=False)} terungkap bagi Tim Jahat" + (f" (tadinya tampil sebagai {fake})." if fake else "."), "info", [spy.seat])


def _spy_reveal(m: Match, p: P, tgt: P) -> None:
    """Sorcerer meramal Mata-mata. Malam 1 hanya Sorcerer yang tahu (rekannya diberi tahu pagi hari, saat roster dibentuk dan Mata-mata
    tidak dimasukkan sebagai rekan palsu); mulai malam 2 seluruh Tim Jahat langsung tahu."""
    if tgt.role != "Mata-mata":
        return
    if m.night_no == 1:
        m.sorc_pending_spy = True
        m.note(p.seat, f"Pemain {tgt.seat} adalah Mata-mata. Rekanmu baru diberi tahu besok pagi.", "result")
    else:
        expose_spy(m, tgt)


def run_instant(m: Match, p: P, ab: str, src: str, it: dict) -> str | None:
    sid = ab + (f"@{src}" if src else "")
    tg = it["targets"]
    out = None
    if ab in ("divine", "sorc_divine"):
        lines = []
        for s in tg:
            x = m.p(s)
            lines.append(f"Pemain {s} ({x.name}) adalah {x.role}.")
            m.knowledge[p.seat][s] = x.role
            m.tl(f"{m.lab(p.seat)} {'meramal' if ab == 'sorc_divine' else 'menerawang'} {m.lab(s)}.", "info", [p.seat, s])
            m.mine(p.seat, f"Kamu {'meramal' if ab == 'sorc_divine' else 'menerawang'} {m.lab(s, role=False)}: {x.role}.")
            if ab == "sorc_divine":
                txt = f"Ramalan Sorcerer: pemain {s} adalah {x.role}."
                if m.night_no == 1:
                    m.sorc_night1.append(txt)
                else:
                    for e in m.alive():
                        if e.faction == EVIL and e.seat != p.seat:
                            m.knowledge[e.seat][s] = x.role
                            m.note(e.seat, txt, "result")
                _spy_reveal(m, p, x)
        out = " ".join(lines)
        m.note(p.seat, ("Ramalan: " if ab == "sorc_divine" else "Penerawangan: ") + out, "result")
        if len(tg) == 2 and armed(p):
            p.st["althea"]["armed"] = False
    elif ab == "trait_inspect":
        x = m.p(tg[0])
        out = f"Pemain {x.seat} ({x.name}): faksi {('Tim Baik', 'Tim Jahat', 'Netral')[[GOOD, EVIL, NEUTRAL].index(x.faction)]}, role {x.role}."
        p.st["uses"]["inspect"] -= 1
        m.knowledge[p.seat][x.seat] = x.role
        m.tl(f"{m.lab(p.seat)} menyelidiki {m.lab(x.seat)}.", "info", [p.seat, x.seat])
        m.mine(p.seat, f"Kamu menyelidiki {m.lab(x.seat, role=False)}: {x.role}.")
        m.note(p.seat, "Investigasi: " + out, "result")
    elif ab in ("potion_make", "potion_make2"):
        p.st["brew"][it["option"]] += 1                  # baru masuk stok saat pagi (night.morning) -> siap dipakai malam berikutnya
        if ab == "potion_make2":
            p.st["althea"]["armed"] = False
        nm = "racun" if it["option"] == "poison" else "obat"
        out = (f"Ramuan {nm} diracik dan siap dipakai mulai malam berikutnya. Stok sekarang: racun {p.st['potions']['poison']}, "
               f"obat {p.st['potions']['cure']}.")
        m.tl(f"{m.lab(p.seat)} meracik ramuan {nm} (siap dipakai mulai malam berikutnya).", "act", [p.seat])
        m.mine(p.seat, f"Kamu meracik ramuan {nm}; siap dipakai mulai malam berikutnya.")
    elif ab == "attach":
        host = m.p(tg[0])
        althea_attach(m, p, host)
        m.knowledge[p.seat][host.seat] = host.role
        p.st["uses"]["attach"] -= 1
        out = f"Kamu menempel pada pemain {host.seat} ({host.name}), {host.role}. Kamu kini mengikuti tim host."
        m.note(p.seat, out, "result")
        m.tl(f"{m.lab(p.seat)} menempel pada {m.lab(host.seat)}.", "act", [p.seat, host.seat])
        m.mine(p.seat, f"Kamu menempel pada {m.lab(host.seat, role=False)} ({host.role}).")
        althea_share(m, p)
    elif ab == "althea_activate":
        host = m.p(p.st["host"])
        althea_activate(m, host)
        p.st["uses"]["activate"] -= 1
        out = "Buff host diaktifkan."
        m.tl(f"{m.lab(p.seat)} mengaktifkan buff untuk hostnya, {m.lab(host.seat)}.", "act", [p.seat, host.seat])
        m.mine(p.seat, f"Kamu mengaktifkan buff untuk {m.lab(host.seat, role=False)}.")
    elif ab == "shadow_attach":
        p.st.update(shadow_host=tg[0], shadow_since=m.night_no)
        p.st["uses"]["attach"] -= 1
        out = f"Kamu menempel pada pemain {tg[0]}. Jika ia mati sebelum kamu berpindah, kamu ikut mati."
        m.note(p.seat, out, "result")
        m.tl(f"{m.lab(p.seat)} menempel pada {m.lab(tg[0])}.", "act", [p.seat, tg[0]])
        m.mine(p.seat, f"Kamu menempel pada {m.lab(tg[0], role=False)}.")
    m.instant[(p.seat, sid)] = out or ""
    return out


# ---------------------------------------------------------------- Althea
def althea_attach(m: Match, a: P, host: P) -> None:
    a.st["host"] = host.seat
    a.votes = 0
    host.st["althea"] = {"by": a.seat, "armed": False, "vote": True, "activated": False, "active_kind": host.role in ACTIVE_BUFF}
    r = host.role
    if r == "Warga Desa Pria":
        host.st["regen"] = 2
    elif r == "Thorn":
        host.st["thorn_x2"] = True
    elif r == "Impostor":
        host.st["conceal"] = True
    elif r == "Ghost":
        host.st["ghost_dmg"] = 6
    elif r == "Dukun":
        host.st["curse_amt"] = 3
    elif r == "Greed":
        host.st["bonus"] = host.st.get("bonus", 0) + 2
    elif r == "Survivor":
        host.st["immune"] = host.st.get("immune", 0) + 1
    elif r == "Trait":
        host.st["trait_vote"] = 1
    elif r == "Cassel":
        host.st["drain_amt"] = 2
    elif r == "Bayangan" and not host.st.get("transferred"):
        host.st["fast_transfer"] = True
    m.knowledge[host.seat][a.seat] = "Althea"              # host melihat role Althea, sama seperti Althea melihat role host
    if r == "Ghost":
        tail = (" serta dua buff khusus: damage arwahmu naik menjadi 0,6 (langsung aktif) dan kemampuan bunuh diri untuk langsung berubah ke "
                "wujud arwah dan menyerang (menunggu diaktifkan Althea). Buff tetap berlaku walau Althea gugur; Althea ikut gugur bila kamu gugur.")
    elif host.role in ACTIVE_BUFF:
        tail = " dan buff khusus role (menunggu diaktifkan)."
    else:
        tail = " serta buff pasif role yang langsung aktif."
    m.note(host.seat, f"Pemain {a.seat} ({a.name}) adalah Althea dan menempel padamu. Berkah: +1 vote tambahan (pakai saat voting)" + tail, "info")


def althea_share(m: Match, a: P) -> None:
    """Althea yang menempel pada anggota Tim Jahat atau tim Myth terlihat oleh seluruh timnya, supaya tidak terbunuh tanpa sengaja.
    (Tim Baik tidak saling mengenal, jadi hanya host yang tahu.)"""
    if not (a.alive and a.st.get("host")):
        return
    host = m.p(a.st["host"])
    team = m.team(host)
    if team == "evil":
        if not m.evil_known:
            return                                           # roster dibentuk pagi 1 (night.morning), lalu fungsi ini dipanggil lagi
        members = [e for e in m.players if e.faction == EVIL and e.seat in m.evil_mates]
        for e in members:
            m.evil_mates[e.seat].add(a.seat)
    elif team == "myth":
        members = [e for e in m.players if e.role in ("Myth", "Legend") and e.alive]
    else:
        return
    for e in members:
        if e.seat in (host.seat, a.seat):
            continue
        m.knowledge[e.seat][a.seat] = "Althea"
        if e.alive:
            m.note(e.seat, f"Althea (pemain {a.seat}) menempel pada {host.role} (pemain {host.seat}), anggota timmu. Jangan membunuhnya.", "result")


def myth_team_share(m: Match, myth: P, legend: P) -> None:
    """Legend baru dan seluruh tim Myth (Myth + Legend yang masih hidup) langsung saling mengenal, pada saat rekrutmen selesai
    (sama seperti hasil ramalan Sorcerer yang langsung terlihat rekan). Pemain yang sudah gugur sudah terbuka perannya."""
    for e in m.players:
        if e.seat == legend.seat or not e.alive or e.role not in ("Myth", "Legend"):
            continue
        m.knowledge[e.seat][legend.seat] = "Legend"
        m.knowledge[legend.seat][e.seat] = e.role
        if e.seat != myth.seat:                     # Myth sudah diberi tahu lewat catatan rekrutmennya
            m.note(e.seat, f"Legend baru direkrut Myth: pemain {legend.seat} ({legend.name}). Ia kini bagian dari timmu.", "result")
            m.note(legend.seat, f"Anggota timmu: pemain {e.seat} ({e.name}) adalah {e.role}.", "result")
    m.knowledge[legend.seat][myth.seat] = "Myth"
    m.knowledge[myth.seat][legend.seat] = "Legend"


def althea_share_new_legend(m: Match, legend: P) -> None:
    """Legend baru langsung mengenali Althea yang menempel pada tim Myth; bila Legend itu sendiri host Althea, timnya kini ikut melihat Althea."""
    for a in m.players:
        if a.role == "Althea" and a.alive and a.st.get("host"):
            if a.st["host"] == legend.seat:
                althea_share(m, a)
            elif m.team(m.p(a.st["host"])) == "myth":
                m.knowledge[legend.seat][a.seat] = "Althea"
                m.note(legend.seat, f"Althea (pemain {a.seat}) menempel pada anggota timmu (pemain {a.st['host']}). Jangan membunuhnya.", "result")


def althea_activate(m: Match, host: P) -> None:
    al = host.st["althea"]
    al["activated"] = True
    r, u = host.role, host.st["uses"]
    cap = {"Warga Desa Wanita": "override", "Hakim": "trial", "Dream Maker": "dream", "Soulweaver": "revive", "Penghasut": "cancel"}
    if r in cap:
        u[cap[r]] = u.get(cap[r], 0) + 1
    elif r == "Myth":
        u["recruit"] += 1
        host.st["extra_recruit"] = host.st.get("extra_recruit", 0) + 1
    elif r == "Legend":
        host.st["old_armed"] = True
    else:
        al["armed"] = True
    m.note(host.seat, "Buff Althea diaktifkan: kemampuan tambahan tersedia, pakai kapan pun kamu mau.", "result")

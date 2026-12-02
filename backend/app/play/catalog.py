"""Katalog yang dikirim ke frontend: kartu role, dokumen aturan, avatar, preset timer.

Sumber kebenaran angka dasar (HP, HP maksimal, bobot vote, faksi) adalah `app/roles.py`.
`meta_data.json` hanya berisi teks deskriptif; di sini teks itu disinkronkan dengan roles.py dan
dikoreksi (kondisi menang role netral mengikuti rangkuman aturan).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from ..roles import ROLE_BY_NAME, ROLES

DATA = Path(__file__).with_name("meta_data.json")
PATCH_DATA = Path(__file__).with_name("patch_notes.json")
LORE_DATA = Path(__file__).with_name("lore_data.json")
PATCH_KINDS = ("buff", "nerf", "adjust", "revamp")
LIMITS = {"players": 11, "name_max": 16, "chat_max": 200}

# Kondisi menang role netral (ditampilkan di Daftar Role, bukan di halaman Aturan).
NEUTRAL_WIN = {
    "Penipu": "Menang jika dirinya dieliminasi lewat voting. Jika sedang ditempeli Althea, ia juga menang saat hasil voting seri dan dirinya termasuk pemain yang seri.",
    "Vampir": "Menang jika berhasil membunuh dua pemain dengan Penghisapan dan masih hidup saat kemenangan diperiksa.",
    "Myth": "Menang jika masih punya sedikitnya satu Legend hidup dan seluruh Tim Baik, Tim Jahat, netral pengganggu lain, serta netral aktif (Penipu, Trait yang belum membunuh) sudah tereliminasi. Survivor dan Althea yang sudah menempel tidak perlu dieliminasi.",
    "Legend": "Bagian dari tim Myth: menang bersama Myth. Jika Myth mati, semua Legend ikut mati.",
    "Althea": "Menang jika pemain yang ditempelinya menang, bahkan jika Althea sudah mati.",
    "Cassel": "Langsung menang saat HP-nya mencapai 3,0.",
    "Survivor": "Menang bersama pihak pemenang jika masih hidup di akhir permainan. Tidak dihitung dalam jumlah Tim Baik maupun Tim Jahat.",
    "Trait": ("Belum membunuh: ikut menang bila Tim Baik menang, walau sudah mati. Setelah membunuh: menjadi netral pengganggu yang berpihak pada Tim Jahat; "
              "ikut menang bila Tim Jahat menang (walau sudah mati), tidak dihitung dalam jumlah Tim Jahat dan tidak menghalangi kemenangan mereka. "
              "Jika dieliminasi lewat voting, kalah."),
}
# Catatan tambahan untuk pemain (bukan pertanyaan klarifikasi pengembang).
EXTRA_NOTES = {
    "Legend": ["Tidak dibagikan saat permainan dimulai; hanya didapat lewat rekrutmen Myth."],
    "Myth": ["Jika Myth belum punya Legend, Myth tidak dapat memenangkan permainan."],
    "Penerawang": ["Selalu ada di setiap permainan (komposisi 11 pemain)."],
    "Sorcerer": ["Selalu ada di setiap permainan (komposisi 11 pemain)."],
}
# Pemakaian skill (kunci st["uses"]) untuk menampilkan sisa pemakaian di panel Info.
USES_KEY = {
    "Deteksi aktivitas": "detect", "Override voting": "override", "Sidang khusus": "trial", "Malam mimpi": "dream",
    "Kebangkitan": "revive", "Pengorbanan": "sacrifice", "Pembatalan voting": "cancel", "Pengalihan vote": "redirect",
    "Menempel": "attach", "Attachment": "attach", "Berpindah": "transfer", "Rekrutmen": "recruit",
    "Pembunuhan": "kill", "Investigasi": "inspect", "Pemulihan Massal": "mass_heal",
}
DEC = re.compile(r"(?<=\d)\.(?=\d)")


def _id(text: str) -> str:
    """Pemisah desimal gaya Indonesia (0.4 -> 0,4)."""
    return DEC.sub(",", text)


@lru_cache(maxsize=1)
def _raw() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def role_cards() -> list[dict]:
    out = []
    by_name = {c["name"]: c for c in _raw()["roles"]}
    for r in ROLES:
        c = dict(by_name[r.name])
        c["faction"] = r.faction
        c["faction_label"] = {"good": "Tim Baik", "evil": "Tim Jahat", "neutral": "Netral"}[r.faction]
        c["hp"] = r.hp
        c["max_hp"] = r.max_hp if r.max_hp is not None else r.hp
        c["votes"] = r.votes
        c["tagline"] = _id(c["tagline"])
        c["skills"] = [{**s, "text": _id(s["text"])} for s in c["skills"]]
        c["althea_buff"] = _id(c.get("althea_buff") or "")
        c["win_condition"] = NEUTRAL_WIN.get(r.name) if r.faction == "neutral" else None
        # pertanyaan klarifikasi pengembang tidak ditampilkan ke pemain
        c["notes"] = [_id(n) for n in c.get("notes", []) if not n.strip().endswith("?")] + EXTRA_NOTES.get(r.name, [])
        out.append(c)
    return out


@lru_cache(maxsize=1)
def card_by_name() -> dict[str, dict]:
    return {c["name"]: c for c in role_cards()}


@lru_cache(maxsize=1)
def rules_doc() -> dict:
    doc = json.loads(json.dumps(_raw()["rules"]))
    doc["neutral_note"] = ("Kondisi menang role netral berbeda-beda dan ditulis di kartu masing-masing role pada halaman Daftar Role. "
                           "Pemeriksaan kemenangan selalu berurutan: Penipu, Vampir dan Cassel, Myth, Tim Jahat, Tim Baik, lalu Survivor dan Trait.")
    doc["cycle"] = [{"title": c["title"], "text": _id(c["text"])} for c in doc["cycle"]]
    for key in ("win_good", "win_evil", "damage", "voting"):
        sec = doc[key]
        sec["bullets"] = [_id(b) for b in sec["bullets"]]
        if sec.get("intro"):
            sec["intro"] = _id(sec["intro"])
    doc["win_evil"]["bullets"] = [
        "Seluruh netral pengganggu (Vampir, Myth, Legend, Cassel, Althea yang belum menempel) sudah tereliminasi.",
        "Trait yang sudah membunuh berpihak pada Tim Jahat: ia tidak menghalangi kemenangan mereka, tidak dihitung dalam jumlah Tim Jahat, dan ikut menang bersama mereka.",
        "Jumlah Tim Baik + netral aktif (Penipu, Trait yang belum membunuh) yang hidup kurang dari atau sama dengan jumlah Tim Jahat yang hidup.",
        "Netral pasif (Survivor, Althea yang sudah menempel) tidak dihitung.",
    ]
    doc["win_good"]["bullets"] = [
        "Seluruh anggota Tim Jahat sudah dieliminasi.",
        "Seluruh netral pengganggu (termasuk Trait yang sudah membunuh) sudah dieliminasi.",
        "Netral aktif dan netral pasif tidak harus dieliminasi.",
    ]
    doc["voting"]["bullets"].append("Pemain berjatah vote 0 (Myth, Trait, Althea yang sudah menempel) tidak dapat memberi suara: menu votenya dinonaktifkan.")
    doc["tips"] = [_id(t) for t in doc["tips"]]
    doc["composition"] = ("11 pemain: 6 Tim Baik (selalu ada Penerawang), 3 Tim Jahat (selalu ada Sorcerer), dan 2 Netral. "
                          "Setiap role hanya muncul sekali. Role dibagikan acak dan hanya kamu yang tahu rolemu.")
    doc["hp_note"] = ("HP pemain lain tidak ditampilkan karena HP awal tiap role berbeda dan akan membocorkan role. "
                      "Kamu hanya melihat HP-mu sendiri; HP semua pemain terbuka di layar hasil.")
    return doc


@lru_cache(maxsize=1)
def patch_notes() -> dict:
    """Catatan pembaruan untuk halaman Daftar Role: entri terbaru di atas; teks sebelum/sesudah memakai desimal Indonesia."""
    doc = json.loads(PATCH_DATA.read_text(encoding="utf-8"))
    entries = [{**e, "title": _id(e["title"]), "before": _id(e["before"]), "after": _id(e["after"])} for e in doc["entries"]]
    entries.sort(key=lambda e: e["at"], reverse=True)          # format ISO dengan zona waktu yang sama -> urutan teks = urutan waktu
    return {"version": doc["version"], "kinds": doc["kinds"], "entries": entries}


@lru_cache(maxsize=1)
def lore() -> dict:
    """Cerita utama, lore tiap role, dan relasi antar karakter (bersumber dari dokumen Lore & Relasi Karakter)."""
    return json.loads(LORE_DATA.read_text(encoding="utf-8"))


def meta() -> dict:
    from .room import AVATARS, PRESETS  # impor lambat: hindari siklus
    return {
        "roles": role_cards(),
        "rules": rules_doc(),
        "patch_notes": patch_notes(),
        "avatars": AVATARS,
        "limits": LIMITS,
        "timer_presets": [{"key": k, "label": k.capitalize(), "night": v[0], "discussion": v[1], "voting": v[2]} for k, v in PRESETS.items()],
    }


def check() -> list[str]:
    """Pemeriksaan konsistensi katalog (dipakai tes)."""
    errs = []
    names = {c["name"] for c in role_cards()}
    for r in ROLES:
        if r.name not in names:
            errs.append(f"role {r.name} tidak punya kartu")
    for c in role_cards():
        if c["faction"] == "neutral" and not c["win_condition"]:
            errs.append(f"role netral {c['name']} tanpa kondisi menang")
        if c["name"] not in ROLE_BY_NAME:
            errs.append(f"kartu {c['name']} tidak ada di roles.py")
    kinds = {k["kind"] for k in patch_notes()["kinds"]}
    ids = set()
    for e in patch_notes()["entries"]:
        if e["id"] in ids:
            errs.append(f"catatan pembaruan {e['id']} ganda")
        ids.add(e["id"])
        if e["kind"] not in kinds or e["kind"] not in PATCH_KINDS:
            errs.append(f"catatan pembaruan {e['id']} berjenis tidak dikenal: {e['kind']}")
        for r in e["roles"]:
            if r not in ROLE_BY_NAME:
                errs.append(f"catatan pembaruan {e['id']} menyebut role tak dikenal: {r}")
        if not (e["title"].strip() and e["before"].strip() and e["after"].strip()):
            errs.append(f"catatan pembaruan {e['id']} belum lengkap")
    lr = {r["name"]: r for r in lore()["roles"]}
    for r in ROLES:
        if r.name not in lr:
            errs.append(f"role {r.name} tidak punya lore")
        elif lr[r.name]["faction"] != r.faction:
            errs.append(f"faksi lore {r.name} berbeda dari roles.py")
    for r in lr.values():
        for rel in r["relations"]:
            if rel["target_is_role"] != (rel["target"] in lr):
                errs.append(f"relasi {r['name']} -> {rel['target']} salah menandai target role")
    return errs

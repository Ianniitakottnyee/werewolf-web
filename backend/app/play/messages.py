"""Teks pengumuman kematian dan kejadian (bahasa Indonesia), mengikuti dokumen "Pesan Kematian".

Penyebab kematian disimpan sebagai KUNCI (mis. "phys", "magic") di `st["death_causes"]`; teks tampilannya dibentuk di sini,
sehingga satu-satunya tempat yang perlu diubah untuk mengganti kalimat pengumuman adalah berkas ini.
"""
from __future__ import annotations

# Kunci penyebab -> predikat setelah kata "mati". Urutan di bawah juga urutan tampil bila penyebabnya banyak (aturan 9.2).
PHRASE = {
    "shoot": "tertembak",                       # Pemburu: peluru perak (true damage)
    "trait": "dibunuh penghianat",              # Trait: belati takdir (true damage)
    "phys": "tercabik",                         # Tim Jahat: physical damage (Werewolf, Greed, Penghasut, Bayangan)
    "legend": "diburu kekuatan alam",           # Legend: utusan hutan
    "magic": "terserang energi kelam",          # Tim Jahat: magic damage (Sorcerer, Dukun, Ghost)
    "curse": "terkutuk",                        # Dukun: kutukan berkelanjutan
    "poison": "diracun",                        # Penyihir: racun
    "drain": "mengering dan layu",              # Vampir: drain
    "starve": "mengering dan layu",             # Vampir: gagal menghisap sampai HP habis (pesan sama dengan drain)
    "cassel": "kehabisan darah",                # Cassel: isapan energi (mustahil membunuh karena batas 0,3, tapi tetap disiapkan)
    "thorn": "tertusuk duri",                   # Thorn: pantulan (juga duri warisan Awakening)
    "hunter": "diliputi rasa bersalah",         # Pemburu menembak Tim Baik
    "victim": "mengorbankan diri",              # Victim: pengorbanan (juga Althea yang menggantikannya)
    "suicide": "bunuh diri",                    # Ghost (buff Althea): bunuh diri untuk langsung menjadi arwah
    "impostor": "dibunuh impostor",             # Impostor: pasca-voting
    "althea_host": "seiring padamnya inangnya",  # Althea: inang tewas
    "myth": "kehilangan sumber hidupnya",       # Legend: Myth gugur
}
ORDER = list(PHRASE)

# Kalimat penuh (tidak memakai kata "mati").
STANDALONE = {
    "vote_redirect": "dieksekusi akibat tuduhan yang berbelok",     # Survivor mengalihkan eksekusi
    "vote": "dieksekusi warga desa",                                # voting biasa, sidang Hakim, override Warga Desa Wanita
    "shadow_lost": "lenyap dalam bayangan",                         # Bayangan: inang tewas sebelum berpindah
}

CANCEL_VOTE = "Sesi voting dibatalkan! Hari ini tidak ada yang dieksekusi."


def join_id(parts: list[str]) -> str:
    """["a"] -> a; ["a","b"] -> a dan b; ["a","b","c"] -> a, b, serta c."""
    if len(parts) <= 1:
        return "".join(parts)
    if len(parts) == 2:
        return f"{parts[0]} dan {parts[1]}"
    return ", ".join(parts[:-1]) + f", serta {parts[-1]}"


def death_sentence(name: str, causes: list[str]) -> str:
    for k in ("vote_redirect", "vote", "shadow_lost"):
        if k in causes:
            return f"{name} {STANDALONE[k]}."
    phrases = list(dict.fromkeys(PHRASE[k] for k in ORDER if k in causes))
    return f"{name} mati {join_id(phrases)}." if phrases else f"{name} gugur."


def revived_sentence(name: str) -> str:
    return f"{name} telah dibangkitkan."


def hp(x: int) -> str:
    """HP persepuluh -> teks gaya Indonesia (13 -> 1,3)."""
    return f"{x / 10:.1f}".replace(".", ",")

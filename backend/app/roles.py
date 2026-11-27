"""Canonical role identity and base attributes for Werewolf Simulation Lab.

Starting HP and maximum HP are separate. Role-specific skills are not yet all
implemented; this catalog is the source of truth for base role attributes.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

Faction = Literal["good", "evil", "neutral"]

@dataclass(frozen=True)
class Role:
    name: str
    faction: Faction
    gender: str
    hp: float                 # starting HP
    max_hp: float | None      # None means cap is captured from current HP
    votes: int
    description: str

    def __post_init__(self):
        for label, value in (("HP awal", self.hp), ("HP maksimal", self.max_hp)):
            if value is None:
                continue
            decimal_value = Decimal(str(value))
            if decimal_value < 0 or decimal_value != decimal_value.quantize(Decimal("0.1")):
                raise ValueError(f"{label} role {self.name} harus nonnegatif dan maksimal 1 angka desimal.")
        if self.max_hp is not None and self.hp > self.max_hp:
            raise ValueError(f"HP awal role {self.name} tidak boleh melebihi HP maksimal.")


# Starting HP values remain as they were in v0.8.0. The newly supplied values
# are maximum HP, not a replacement for starting HP.
ROLES: tuple[Role, ...] = (
    # Good (14)
    Role("Warga Desa Pria", "good", "L", 1.0, 1.5, 1, "Regenerasi +0,1 setiap pagi; skill observasi 1x."),
    Role("Warga Desa Wanita", "good", "P", 1.0, 1.0, 1, "Override hasil voting 1x."),
    Role("Penjaga", "good", "L", 1.5, 1.5, 1, "Melindungi satu pemain dari physical damage setiap malam."),
    Role("Penerawang", "good", "P", 1.0, 1.0, 1, "Mengetahui role asli satu pemain setiap malam."),
    Role("Penyihir", "good", "P", 1.0, 1.5, 1, "Membuat ramuan racun atau obat."),
    Role("Pemburu", "good", "L", 1.5, 1.5, 1, "Menembak satu pemain setiap malam; risiko salah sasaran."),
    Role("Dokter", "good", "P", 1.0, 1.0, 1, "Menyembuhkan dengan nilai acak sesuai progres belajar."),
    Role("Mata-mata", "good", "L", 1.0, 1.0, 1, "Mengunjungi pemain dan dapat mengidentifikasi penyerang."),
    Role("Dream Maker", "good", "P", 1.0, 1.0, 1, "Mengubah satu malam menjadi mimpi; aksi batal, informasi tetap."),
    Role("Soulweaver", "good", "P", 0.1, 1.0, 1, "Menghidupkan satu pemain mati sebanyak 1x."),
    Role("Thorn", "good", "P", 0.9, 2.0, 1, "Memantulkan damage yang diterima."),
    Role("Hakim", "good", "L", 1.0, 1.0, 1, "Membatasi voting pada 2–4 pemain sebanyak 1x."),
    Role("Victim", "good", "L", 1.0, 1.0, 1, "Mengorbankan diri untuk menyelamatkan pemain yang akan mati malam itu."),
    Role("Awakening", "good", "L", 1.0, 1.5, 1, "Mewarisi skill pemain tim baik yang mati."),
    # Evil (8)
    Role("Werewolf", "evil", "L", 1.0, 1.5, 1, "Menyerang dengan 0,8 physical damage."),
    Role("Sorcerer", "evil", "P", 0.2, 1.0, 1, "Meramal role dan memberi 1 magic damage."),
    Role("Greed", "evil", "L", 1.0, 1.0, 1, "Serangan physical damage yang meningkat 0,2 setiap malam."),
    Role("Ghost", "evil", "P", 0.1, 1.0, 1, "Aktif membunuh setelah dieliminasi."),
    Role("Impostor", "evil", "L", 1.0, 1.0, 1, "Membunuh setelah setiap voting dan kemudian terungkap."),
    Role("Dukun", "evil", "X", 1.0, 1.0, 1, "Memberi 0,4 magic damage dan kutukan berkelanjutan."),
    Role("Penghasut", "evil", "P", 1.0, 1.0, 1, "Dapat membatalkan voting atau menumpuk damage dari vote tersimpan."),
    Role("Bayangan", "evil", "X", 0.5, 0.5, 1, "Menempel lalu berpindah dengan true damage."),
    # Neutral (8; Myth and Legend are separate role identities)
    Role("Vampir", "neutral", "L", 0.1, 2.0, 1, "Menghisap magic damage dan memulihkan nyawa."),
    Role("Myth", "neutral", "P", 0.1, 0.4, 0, "Merekrut hingga dua Legend dan menang dengan memusnahkan lawan."),
    Role("Legend", "neutral", "-", 1.0, None, 1, "Hasil rekrut Myth; batas maksimal HP mengikuti HP saat menjadi Legend."),
    Role("Althea", "neutral", "P", 0.1, 0.1, 1, "Menempel pada pemain dan memberikan buff khusus role."),
    Role("Cassel", "neutral", "X", 0.5, 3.0, 1, "Menghisap 0,1 magic damage dari pemain dengan batas tertentu."),
    Role("Penipu", "neutral", "L", 1.0, 1.0, 1, "Menang jika dikeluarkan melalui voting."),
    Role("Survivor", "neutral", "L", 0.1, 1.0, 2, "Bertahan hidup dan ikut menang bersama tim pemenang."),
    Role("Trait", "neutral", "L", 1.0, 1.0, 0, "Memiliki true-damage kill 1x dan kemampuan melihat afiliasi 1x."),
)

ROLE_BY_NAME = {role.name: role for role in ROLES}


def public_role_catalog() -> list[dict]:
    return [
        {
            "name": r.name,
            "faction": r.faction,
            "gender": r.gender,
            "starting_hp": r.hp,
            "max_hp": r.max_hp if r.max_hp is not None else r.hp,
            "max_hp_rule": "current_hp_at_conversion" if r.max_hp is None else "fixed",
            "votes": r.votes,
            "description": r.description,
        }
        for r in ROLES
    ]

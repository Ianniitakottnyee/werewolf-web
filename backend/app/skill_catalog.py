"""Structured role-skill reference. Catalog documentation is not engine implementation."""
from copy import deepcopy

ROLE_SKILLS = {
    "Warga Desa Pria": [
        {"name": "Regenerasi", "type": "passive", "timing": "setiap pagi", "uses": "unlimited", "effect": "+0.1 HP setiap pagi."},
        {"name": "Deteksi aktivitas", "type": "active", "timing": "malam yang dipilih", "uses": 1, "effect": "Melihat semua pemain yang beraktivitas (hanya status aktif/tidak), lalu memilih satu untuk mengetahui aksi yang dilakukannya."},
    ],
    "Warga Desa Wanita": [{"name": "Override voting", "type": "active", "timing": "fase voting", "uses": 1, "effect": "Menentukan secara absolut pemain yang keluar; menggantikan hasil voting normal."}],
    "Penjaga": [{"name": "Perlindungan", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Melindungi satu pemain dari seluruh physical damage; tidak memblokir magic atau true damage."}],
    "Penerawang": [{"name": "Penerawangan", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Mengetahui role asli satu pemain."}],
    "Penyihir": [{"name": "Ramuan", "type": "active", "timing": "malam", "uses": "membuat satu ramuan per malam; stok dapat ditumpuk", "effect": "Racun memberi 2 magic damage; obat memulihkan 1 HP. Beberapa ramuan dapat digunakan bersamaan. Racun dan obat pada target sama saling membatalkan."}],
    "Pemburu": [{"name": "Tembakan", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Menembak satu pemain dengan true damage. Jika target jahat/netral, target mati dan Pemburu hidup; jika target baik, keduanya mati."}],
    "Dokter": [{"name": "Perawatan", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Menyembuhkan satu pemain sebesar nilai acak 0.2–0.7. Jika memilih belajar/tidak menyembuhkan, batas bawah naik 0.1 pada malam berikutnya; batas atas tetap 0.7."}],
    "Mata-mata": [{"name": "Pengintaian", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Mengunjungi satu pemain. Jika target dibunuh malam itu, mengetahui seluruh pembunuh yang menyerangnya. Bagi tim jahat, Mata-mata dipersepsikan sebagai anggota tim jahat dan kunjungannya terlihat seperti tindakan menyerang. Tim jahat tidak dapat menyerang Mata-mata sampai Sorcerer mengungkap role aslinya."}],
    "Victim": [{"name": "Pengorbanan", "type": "active", "timing": "malam", "uses": 1, "effect": "Mengorbankan diri untuk menyelamatkan hanya pemain yang akan mati malam itu, termasuk pemain tim jahat. Setiap yang diselamatkan memiliki tepat 0.1 HP. Kematian akibat Impostor setelah voting tidak dapat diselamatkan. Victim tetap mati meskipun tidak ada yang diselamatkan."}],
    "Thorn": [{"name": "Duri pantul", "type": "passive", "timing": "ketika menerima damage", "uses": "setiap serangan", "effect": "Setiap penyerang menerima pantulan sesuai damage yang diberikannya. Jika Thorn bertahan, pantulan tiap penyerang dibatasi HP Thorn sebelum serangan. Jika Thorn mati karena serangan gabungan, setiap penyerang menerima seluruh HP Thorn sebelum serangan; pantulan tidak dibagi."}],
    "Hakim": [{"name": "Sidang khusus", "type": "active", "timing": "setelah semua vote awal masuk", "uses": 1, "effect": "Memilih 2–4 kandidat; vote awal di-reset dan voting diulang hanya di antara kandidat. Semua pemain hidup wajib memilih kandidat."}],
    "Dream Maker": [{"name": "Malam mimpi", "type": "active", "timing": "malam", "uses": 1, "effect": "Membatalkan seluruh aksi non-informasi malam itu; aksi informasi tetap memberikan informasi. Impostor dan Warga Desa Pria tidak terpengaruh karena aksi mereka bukan aksi malam."}],
    "Soulweaver": [{"name": "Kebangkitan", "type": "active", "timing": "malam", "uses": 1, "effect": "Menghidupkan satu pemain mati dengan 0.1 HP. Soulweaver mendapat informasi siapa yang akan mati malam itu."}],
    "Awakening": [{"name": "Pewarisan skill", "type": "passive", "timing": "ketika pemain tim baik mati", "uses": "satu penggunaan per skill warisan; pasif permanen", "effect": "Mewarisi skill pemain tim baik yang mati, mengikuti cara penggunaan dan risikonya. Skill dapat disimpan dan dipilih; maksimal satu skill digunakan per malam (maksimal lima skill warisan karena total tim baik enam pemain termasuk Awakening). Skill pasif menjadi pasif permanen. Jika Awakening mati, seluruh skill warisan hilang dan tidak diwariskan lagi."}],
    "Werewolf": [{"name": "Serangan fisik", "type": "team_action", "timing": "malam", "uses": "setiap malam", "effect": "Damage dasar 0.8 physical. Pemain tim jahat dapat memilih target serangan masing-masing dan menggabungkan serangan pada target yang sama (burst).", "status": "confirmed"}],
    "Sorcerer": [
        {"name": "Serangan sihir", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Membunuh/menyerang satu pemain dengan 1 magic damage."},
        {"name": "Ramalan", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Mengetahui role satu pemain pada malam yang sama dengan serangannya. Pada malam pertama hasil hanya diketahui Sorcerer; mulai malam kedua hasil langsung dibagikan kepada seluruh tim jahat. Jika target adalah Mata-mata, identitasnya langsung terungkap kepada tim jahat pada malam tersebut."},
    ],
    "Greed": [{"name": "Serangan meningkat", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Menyerang satu pemain dengan 0.3 physical damage pada awalnya; damage saat ini bertambah 0.2 setiap malam. Buff Althea menambah 0.2 satu kali."}],
    "Impostor": [{"name": "Pembunuhan setelah voting", "type": "active", "timing": "setelah setiap sesi voting", "uses": "setiap sesi selama masih hidup", "effect": "Wajib membunuh satu pemain setelah voting. Kematian diumumkan pagi berikutnya dan identitas Impostor terungkap pada hari berikutnya, kecuali aturan concealment Althea berlaku."}],
    "Ghost": [{"name": "Serangan arwah", "type": "active", "timing": "malam setelah Ghost mati", "uses": "setiap malam setelah mati", "effect": "Memberi 0.4 magic damage kepada satu pemain; buff Althea meningkatkan damage menjadi 0.6."}],
    "Dukun": [
        {"name": "Serangan sihir", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Memberi 0.4 magic damage kepada satu target."},
        {"name": "Kutukan", "type": "ongoing_effect", "timing": "setiap malam setelah terkena serangan Dukun", "uses": "satu kutukan per target; tidak dapat ditumpuk", "effect": "Target kehilangan 0.2 magic HP setiap malam. Buff Althea mengubah damage kutukan menjadi 0.3."},
    ],
    "Penghasut": [
        {"name": "Pembatalan voting", "type": "active", "timing": "fase voting", "uses": 1, "effect": "Membatalkan sesi voting; tidak ada pemain yang keluar dan seluruh vote di-reset."},
        {"name": "Vote tersimpan", "type": "active", "timing": "pilihan setiap sesi voting; digunakan pada malam pilihan Penghasut", "uses": "bertambah sesuai jumlah vote yang disimpan", "effect": "Pada setiap sesi voting normal, Penghasut dapat memilih vote, skip, abstain, atau menyimpan jatah voting. Pilihan menyimpan langsung dikonversi menjadi 1 physical damage tersimpan. Damage terakumulasi sampai Penghasut memilih malam untuk menggunakannya; target ditentukan pada malam penggunaan dan seluruh damage diarahkan ke satu target. Damage yang melebihi HP target hangus. Dalam sidang Hakim, Penghasut hanya boleh vote ke kandidat atau abstain."},
    ],
    "Bayangan": [
        {"name": "Menempel", "type": "active", "timing": "malam", "uses": 1, "effect": "Memilih satu pemain hidup untuk ditempeli; harus menempel minimal satu malam sebelum dapat mengambil alih."},
        {"name": "Berpindah", "type": "active", "timing": "malam setelah masa menempel", "uses": 1, "effect": "Bayangan mati dan target yang dipilih mati akibat true damage; jiwa berpindah ke tubuh target. Pesan kematian dikategorikan sebagai serangan tim jahat dan role yang terungkap adalah role tubuh yang diambil alih. Bayangan tidak dapat mengganti target; jika target mati karena faktor eksternal sebelum perpindahan, Bayangan ikut mati."},
    ],
    "Vampir": [{"name": "Penghisapan", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Memilih satu target dan memberi 0.3 magic damage; HP Vampir pulih sebesar damage aktual yang berhasil dihisap. Dengan buff Althea, damage menjadi 0.6 kepada satu target (bukan dua target); pemulihan mengikuti damage aktual maksimal 0.6 dan tidak melebihi HP target yang tersisa. Jika tidak berhasil menghisap, Vampir kehilangan 0.1 HP."}],
    "Myth": [{"name": "Rekrutmen", "type": "active", "timing": "malam", "uses": "2 charge; jadwal awal malam 1 dan 3; charge yang tidak dipakai tidak hangus", "effect": "Merekrut pemain dari faksi mana pun menjadi Legend; skill lama target hilang. HP saat direkrut menjadi HP awal dan maksimal Legend. Jika Legend mati, charge tidak dapat dipakai untuk mengganti. Jika Myth mati, semua Legend mati. Myth menang setelah seluruh tim baik, tim jahat, netral pengganggu lain, dan netral aktif dieliminasi; Legend dan netral pasif tidak perlu dieliminasi."}],
    "Legend": [
        {"name": "Serangan Legend", "type": "active", "timing": "malam", "uses": "setiap malam", "effect": "Membunuh satu pemain dengan 1 physical damage."},
        {"name": "Skill lama", "type": "active", "timing": "sesuai skill asal", "uses": "1x dengan buff Althea", "effect": "Tanpa buff Althea, skill role asal hilang saat menjadi Legend."},
    ],
    "Althea": [{"name": "Attachment", "type": "active", "timing": "malam", "uses": 1, "effect": "Menempel pada satu pemain (tidak boleh Althea lain), memberikan satu vote tambahan yang dapat dipilih host kapan digunakan, serta membuka satu buff khusus sesuai role. Buff aktif harus diaktifkan Althea; setelah aktif, host bebas menggunakan kesempatan tambahan kapan saja dan tidak hangus selama Althea hidup. Buff pasif berjalan otomatis. Jika host mati, Althea langsung mati dan buff yang belum digunakan hangus; kebangkitan host tidak menghidupkan Althea. Althea bergabung secara individual dengan tim/faksi host dan ikut menang jika host menang meskipun Althea mati."}],
    "Cassel": [{"name": "Drain pasif", "type": "passive", "timing": "setiap malam", "uses": "setiap malam", "effect": "Menghisap 0.1 magic HP dari semua pemain yang HP-nya lebih dari 0.3; pemain dengan HP <=0.3 tidak terpengaruh. Buff Althea menaikkan drain menjadi 0.2. Menang saat HP Cassel mencapai 3.0."}],
    "Penipu": [{"name": "Kemenangan voting", "type": "win_condition", "timing": "hasil voting", "uses": "kondisional", "effect": "Menang jika dikeluarkan melalui voting. Pada hasil seri, hanya menang jika termasuk target dengan vote tertinggi dan sedang ditempeli Althea."}],
    "Survivor": [
        {"name": "Pengalihan vote", "type": "passive", "timing": "saat akan dieliminasi melalui voting", "uses": 1, "effect": "Mengalihkan eliminasi secara acak ke pemain hidup lain; tidak dapat memilih dirinya sendiri."},
        {"name": "Informasi kematian", "type": "passive", "timing": "setiap pemain mati", "uses": "unlimited", "effect": "Mengetahui role asli pemain yang mati."},
        {"name": "Kondisi menang", "type": "win_condition", "timing": "akhir permainan", "uses": "kondisional", "effect": "Harus hidup untuk ikut menang dengan tim pemenang. Survivor tidak dihitung sebagai pemain hidup dalam pemeriksaan parity kemenangan tim baik/jahat."},
    ],
    "Trait": [
        {"name": "Pembunuhan", "type": "active", "timing": "malam", "uses": 1, "effect": "Membunuh satu pemain dengan true damage; jika berhasil membunuh, role Trait terungkap."},
        {"name": "Investigasi", "type": "active", "timing": "malam", "uses": 1, "effect": "Mengetahui faksi dan role satu pemain."},
        {"name": "Kondisi menang", "type": "win_condition", "timing": "akhir permainan", "uses": "kondisional", "effect": "Jika tidak pernah membunuh dan tim baik menang, Trait ikut menang meskipun mati. Jika dieliminasi melalui voting, Trait kalah."},
    ],
}

ALTHEA_BUFFS = {
    "Umum": "+1 vote untuk pemain yang ditempeli, ditambah buff khusus role di bawah; masing-masing buff khusus hanya dapat digunakan satu kali.",
    "Warga Desa Pria": "Regenerasi menjadi +0.2 HP setiap pagi.",
    "Warga Desa Wanita": "Dapat melakukan override voting 2 kali.",
    "Penjaga": "Dapat melindungi 2 pemain dalam satu malam.",
    "Penerawang": "Dapat menerawang 2 pemain dalam satu malam.",
    "Penyihir": "Dapat membuat 2 ramuan dalam satu malam.",
    "Pemburu": "Dapat menembak 2 pemain dalam satu malam; jika salah satu atau keduanya salah sasaran (target tim baik), Pemburu ikut mati.",
    "Dokter": "Dapat menyembuhkan 2 pemain dalam satu malam; nilai heal masing-masing diacak.",
    "Mata-mata": "Dapat mengunjungi 2 pemain dalam satu malam.",
    "Victim": "Pada pengorbanan pertama Victim, Althea menggantikan Victim dan mati; Victim tetap hidup sehingga masih dapat melakukan satu pengorbanan berikutnya. Vote tambahan Althea ikut hangus.",
    "Thorn": "Damage pantulan menjadi 2 kali lipat.",
    "Hakim": "Dapat mengadakan sidang 2 kali.",
    "Dream Maker": "Dapat membuat malam mimpi 2 kali.",
    "Soulweaver": "Dapat menghidupkan kembali 2 pemain.",
    "Awakening": "Skill warisan dapat digunakan 2 kali dalam satu aktivasi.",
    "Werewolf": "Damage menjadi 1.6 physical damage pada satu target; tidak dapat dibagi dan hanya dapat digunakan satu kali.",
    "Sorcerer": "Damage tetap 1; dapat meramal 2 pemain dalam satu penggunaan buff.",
    "Greed": "Damage saat ini bertambah 0.2 satu kali; scaling +0.2 setiap malam tetap berjalan.",
    "Impostor": "Pembunuhan pertama setelah voting tidak mengungkap identitas. Jika Althea menempel setelah identitas terungkap, pengungkapan berikutnya dibatalkan sampai Impostor membunuh lagi.",
    "Ghost": "Damage meningkat menjadi 0.6 magic damage.",
    "Dukun": "Damage langsung tetap 0.4; damage kutukan meningkat menjadi 0.3.",
    "Penghasut": "Dapat membatalkan voting 2 kali.",
    "Bayangan": "Dapat berpindah pada malam attachment jika Althea telah menempel sebelum perpindahan. Jika Althea menempel setelah perpindahan, tidak mendapat upgrade skill; hanya aturan +1 vote umum yang berlaku satu kali.",
    "Penipu": "Menang jika termasuk pemain yang seri pada vote tertinggi.",
    "Vampir": "Damage meningkat menjadi 0.6 magic damage kepada satu target; pemulihan mengikuti damage aktual maksimal 0.6.",
    "Myth": "Mendapat 3 charge rekrutmen.",
    "Legend": "Dapat menggunakan skill role asal satu kali.",
    "Survivor": "Mendapat imunitas malam satu kali, termasuk terhadap true damage; pengalihan vote tetap satu kali.",
    "Trait": "+1 vote pada setiap sesi voting.",
    "Cassel": "Drain meningkat menjadi 0.2 magic HP setiap malam.",
}

OPEN_QUESTIONS = [
    {
        "topic": "Vampir + Penjaga",
        "question": "Aturan umum Penjaga hanya memblokir physical damage, sedangkan hisapan Vampir bertipe magic. Apakah perlindungan Penjaga tetap dapat memblokir hisapan Vampir sebagai pengecualian?",
        "status": "needs_clarification",
    },
    {
        "topic": "Sorcerer + Mata-mata pada malam pertama",
        "question": "Jika Sorcerer mengetahui role Mata-mata melalui ramalan malam pertama (yang bersifat privat), apakah Sorcerer sendiri boleh menyerangnya pada malam itu, meskipun anggota tim jahat lain belum mengetahui identitasnya?",
        "status": "needs_clarification",
    },
]

SYSTEM_RULES = {
    "voting": {
        "choices": ["vote", "skip", "abstain"],
        "penghasut_choices": ["vote", "skip", "abstain", "store"],
        "vote": "Pemain dapat memilih pemain lain atau dirinya sendiri.",
        "skip": "Jumlah skip dibandingkan dengan suara tertinggi; jika suara tertinggi <= jumlah skip, tidak ada eliminasi dan status sesi adalah skip.",
        "abstain": "Tidak memilih dan tidak menambah jumlah skip; suara hangus untuk sesi itu.",
        "judge": "Semua pemain hidup wajib mengirim pilihan. Penghasut hanya boleh vote ke kandidat Hakim atau abstain; tidak boleh skip atau menyimpan voting.",
    },
    "evil_team_information": {
        "night_1": "Anggota tim jahat belum mengetahui rekan satu tim; Sorcerer dapat meramal satu role dan hasilnya hanya diketahui Sorcerer.",
        "morning_after_night_1": "Seluruh anggota tim jahat mengetahui identitas dan role rekan satu tim.",
        "night_2_onward": "Hasil ramalan Sorcerer langsung dibagikan kepada tim jahat. Tim jahat tidak dapat menyerang rekan satu tim.",
        "spy": "Mata-mata dipersepsikan sebagai tim jahat dan kunjungannya terlihat sebagai serangan. Tim jahat tidak dapat menyerangnya sampai Sorcerer mengungkap role aslinya.",
        "night_1_friendly_fire": "Serangan sesama anggota tim jahat tetap berlaku pada malam pertama dan dapat membunuh kedua pihak.",
    },
    "neutral_classes": {
        "disruptor": ["Vampir", "Myth", "Legend", "Althea sebelum menempel", "Cassel", "Trait setelah membunuh"],
        "active": ["Penipu", "Trait sebelum membunuh"],
        "passive": ["Survivor", "Althea setelah menempel"],
    },
}


def public_skill_catalog():
    return {
        "roles": deepcopy(ROLE_SKILLS),
        "althea_buffs": deepcopy(ALTHEA_BUFFS),
        "system_rules": deepcopy(SYSTEM_RULES),
        "open_questions": deepcopy(OPEN_QUESTIONS),
        "implementation_note": "Katalog aturan dan status implementasi per modul; belum berarti seluruh skill role sudah diimplementasikan.",
    }

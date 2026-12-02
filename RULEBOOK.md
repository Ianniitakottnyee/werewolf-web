# Werewolf Simulation Lab — Rulebook

## Komposisi permainan

- 11 pemain: 6 tim baik, 3 tim jahat, dan 2 netral.
- Penerawang wajib ada pada tim baik; Sorcerer wajib ada pada tim jahat.
- Tidak ada role duplikat dalam satu permainan.

## Klasifikasi netral dinamis

| Kategori | Role | Pengaruh |
|---|---|---|
| Netral pengganggu | Vampir, Myth, Legend, Cassel, Althea sebelum menempel, Trait setelah membunuh | Dihitung seperti tim jahat |
| Netral aktif | Penipu, Trait sebelum membunuh | Dihitung seperti tim baik |
| Netral pasif | Survivor, Althea setelah menempel | Tidak memengaruhi kondisi kemenangan |

## Kondisi kemenangan dasar

- Tim baik menang jika seluruh tim jahat dan seluruh netral pengganggu dieliminasi.
- Tim jahat menang jika seluruh netral pengganggu dieliminasi dan jumlah tim baik + netral aktif yang masih hidup <= jumlah tim jahat yang masih hidup.
- Myth menang jika seluruh tim baik, tim jahat, netral pengganggu lain, dan netral aktif dieliminasi. Myth dan Legend dikecualikan; netral pasif tidak perlu dieliminasi.
- Survivor tidak dihitung sebagai hidup dalam pemeriksaan parity tim baik/jahat.
- Urutan prioritas pemeriksaan kemenangan khusus yang disepakati: Penipu; Vampir + Cassel; Myth; tim jahat; tim baik; Survivor/Trait. Prioritas ini belum diintegrasikan penuh ke engine.

## Voting

Setiap pemain dapat memilih salah satu:

1. Vote kepada pemain lain atau dirinya sendiri.
2. Skip. Jumlah skip dibandingkan dengan jumlah suara tertinggi. Jika suara tertinggi <= jumlah skip, tidak ada eliminasi dan status sesi adalah `skipped`.
3. Tidak melakukan apa pun (abstain). Abstain tidak menambah suara dan tidak menambah jumlah skip; jatah suara hangus untuk sesi tersebut.

Jika terjadi seri dan jumlah suara tertinggi melebihi jumlah skip, tidak ada pemain yang dieliminasi. Pengecualian Penipu tetap berlaku: Penipu menang pada seri jika termasuk target dengan suara tertinggi dan sedang ditempeli Althea.

### Penghasut

- Pada sesi normal, Penghasut dapat vote, skip, abstain, atau menyimpan voting.
- Setiap voting yang disimpan langsung dikonversi menjadi 1 physical damage tersimpan.
- Damage terakumulasi sampai Penghasut memilih malam untuk menggunakannya. Target dipilih pada malam penggunaan; seluruh damage diarahkan ke satu target.
- Jika damage melebihi HP target, kelebihannya hangus.
- Dalam sesi Hakim, Penghasut hanya boleh vote ke kandidat yang dipilih Hakim atau abstain. Penghasut tidak boleh skip atau menyimpan voting.
- Skill pembatalan voting Penghasut merupakan kemampuan terpisah.

### Hakim dan Warga Desa Wanita

- Hakim memilih 2–4 kandidat setelah seluruh pemain hidup mengirim pilihan awal. Pilihan awal direset dan sesi baru dibatasi pada kandidat Hakim.
- Semua pemain hidup harus mengirim pilihan dalam sesi Hakim. Penghasut boleh abstain sesuai aturan khusus di atas.
- Jika Hakim aktif setelah override Warga Desa Wanita, override dibatalkan tetapi tidak dikonsumsi.

## Althea

- Althea hanya dapat menempel pada satu pemain hidup dan tidak dapat menempel pada Althea lain.
- Setelah menempel, vote Althea menjadi 0. Host mendapat satu vote tambahan yang dapat dipilih kapan digunakan.
- Saat menempel, host dan Althea saling melihat role. Bila host berada di Tim Jahat atau tim Myth, seluruh timnya ikut melihat Althea (agar tidak membunuhnya).
- Buff aktif harus diaktifkan oleh Althea. Setelah aktif, host bebas menggunakan kesempatan tambahan saat itu atau pada malam berikutnya; kesempatan tidak hangus selama Althea hidup.
- Buff pasif berjalan otomatis. Mekanisme tiap buff mengikuti role host.
- Jika host mati karena sebab apa pun, Althea langsung mati. Jika host dibangkitkan Soulweaver, Althea tetap mati. Kematian Althea dicatat sebagai akibat kematian host dan buff yang belum digunakan hangus.
- **Pengecualian host Ghost (v0.15):** buff Althea tetap berlaku di wujud arwah dan tetap berlaku walau Althea gugur lebih dulu; Althea yang menempel pada Ghost tetap otomatis gugur saat Ghost gugur. Buff baru Ghost: setelah diaktifkan Althea, Ghost boleh bunuh diri 1× agar langsung menjadi arwah dan menyerang di malam yang sama.
- Buff Victim: pada pengorbanan pertama, Althea menggantikan Victim dan mati. Victim tetap hidup dan masih dapat melakukan satu pengorbanan berikutnya. Vote tambahan Althea ikut hangus.
- Jika Althea mati sementara host masih hidup, vote tambahan dan buff yang belum digunakan juga hilang.

## Vampir

- Serangan dasar: satu target menerima 0.3 magic damage.
- Dengan buff Althea: satu target menerima 0.6 magic damage, bukan dua target.
- Pemulihan HP sama dengan damage aktual yang berhasil dihisap, maksimal 0.6 saat buff digunakan dan tidak melebihi HP target yang tersisa.
- Jika tidak berhasil menghisap, Vampir kehilangan 0.1 HP.
- Klarifikasi terbuka: apakah perlindungan Penjaga dapat memblokir hisapan Vampir sebagai pengecualian, karena aturan umum Penjaga hanya memblokir physical damage.
- Klarifikasi terbuka: jika Sorcerer mengetahui Mata-mata melalui ramalan privat pada malam pertama, apakah Sorcerer sendiri boleh menyerangnya pada malam tersebut?

## Bayangan

Bayangan tidak dapat mengganti target. Jika host yang ditempeli mati karena faktor apa pun sebelum perpindahan, Bayangan ikut mati.

## Informasi tim jahat dan Mata-mata

- Pada malam pertama, anggota tim jahat belum mengetahui identitas rekan satu tim.
- Pada pagi setelah malam pertama, identitas dan role seluruh anggota tim jahat terungkap kepada sesama anggota.
- Pada malam pertama, anggota tim jahat masih dapat saling menyerang; serangan tetap dihitung normal dan kedua pihak dapat mati.
- Sorcerer dapat meramal satu role pada malam pertama; hasil hanya diketahui Sorcerer. Mulai malam kedua, hasil ramalan langsung dibagikan kepada seluruh tim jahat.
- Mulai malam kedua, anggota tim jahat tidak dapat menyerang rekan satu tim.
- Mata-mata dipersepsikan sebagai anggota tim jahat: sejak pagi pertama ia tampil sebagai rekan dengan role tim jahat palsu, boleh membaca dan mengirim chat tim jahat secara anonim. Kunjungannya terlihat sebagai tanda serangan biasa.
- Pada malam pertama Mata-mata masih bisa diserang (belum ada perlindungan). Mulai malam kedua tim jahat tidak dapat menyerang Mata-mata sampai Sorcerer mengungkap role aslinya. Jika terungkap pada malam kedua atau berikutnya, persepsi berubah langsung pada malam tersebut; Mata-mata lalu tampil sebagai dirinya, boleh diserang, dan tidak lagi mengikuti chat tim jahat.

## Damage, Victim, dan kebangkitan

- Damage dibagi menjadi physical, magic, dan true.
- Penjaga memblokir physical damage; tidak memblokir magic atau true damage.
- True damage mematikan tanpa memperhatikan sisa HP, kecuali perlindungan khusus yang telah disepakati.
- Damage diproses sebelum heal biasa. Pemain yang mencapai 0 HP dalam batch damage mati sebelum heal biasa.
- Victim menyelamatkan pemain yang seharusnya mati pada batch damage langsung dan menetapkan HP mereka tepat 0.1. Damage terhadap pemain yang diselamatkan dibatalkan, bukan dipindahkan ke Victim.
- Victim tetap mati jika menggunakan pengorbanan normal meskipun tidak ada pemain yang diselamatkan.
- Dengan buff Althea, pengorbanan pertama digantikan Althea; Victim tetap hidup untuk satu pengorbanan berikutnya.
- Soulweaver dapat membangkitkan pemain yang mati dengan 0.1 HP. Jika host Althea dibangkitkan, Althea tetap mati.

## Pembaruan aturan v0.15 (mode bermain)

Ringkasan; rincian sebelum → sesudah ada di **Daftar Role → Patch Notes** dan keputusan implementasinya di [ASUMSI.md](ASUMSI.md) bagian E.

- **Survivor:** pasif, lolos dari satu kematian di malam hari (termasuk true damage) dengan HP tersisa 0.1. Buff Althea menambah satu imunitas lagi.
- **Trait:** tidak bisa membunuh Survivor; bila keduanya ada, saling tahu role sejak awal. Trait yang sudah membunuh berpihak pada Tim Jahat: ikut menang bersama mereka (walau mati), tidak dihitung dalam jumlah Tim Jahat dan tidak menghalangi kemenangan mereka; Tim Baik tetap harus menyingkirkannya. Jatah vote Trait 0 → menu voting dinonaktifkan (sama untuk Myth dan Althea yang sudah menempel).
- **Cassel:** drain pasif hanya pada pemain ber-HP > 0.3; skill aktif 1× *Pemulihan Massal*: semua pemain hidup lain pulih ke HP maksimal, Cassel pulih 0.1 per pemain tereliminasi.
- **Dukun:** kutukan dipasang opsional saat menyerang, bisa ditahan lewat *Kutukan Aktif*; bila Dukun gugur kutukannya berlaku sekali lagi lalu berhenti.
- **Legend:** Legend baru, Legend lain, dan Myth saling mengenal begitu rekrutmen selesai.
- **Penyihir:** ramuan yang baru dibuat baru siap dipakai di malam berikutnya.
- **Impostor:** pembunuhan setelah voting opsional; namanya merah bagi semua pemain setelah membunuh.
- **Penghasut:** pembatalan voting tidak diikuti pemungutan suara ulang — langsung lanjut ke malam.

## Batas implementasi v0.14.0

Yang sudah memiliki implementasi dan pengujian pada milestone ini: komposisi role, klasifikasi netral, kondisi kemenangan dasar Good/Evil/Myth, resolver damage generik, voting vote/skip/abstain/store, penyimpanan dan penggunaan damage Penghasut, pembatasan pilihan Hakim, attachment dan aktivasi buff Althea dasar, hubungan kematian host-Althea, substitusi pengorbanan pertama Victim, drain Vampir dasar dan damage buff 0.6, informasi privat tim jahat, ramalan Sorcerer dan pembukaan identitas Mata-mata.

Yang belum lengkap: AI strategis, seluruh kemampuan role dan seluruh interaksi buff Althea, efek berkelanjutan, urutan penuh seluruh aksi malam, semua kondisi kemenangan khusus dan prioritasnya, Survivor/Trait/Althea win resolution, batch simulation, analitik balance, autentikasi API, serta penyimpanan permanen. Katalog skill adalah referensi aturan, bukan bukti seluruh skill dapat dimainkan.

## Mode bermain (`backend/app/play`)

Mode bermain web mengimplementasikan **seluruh 30 role**, urutan penyelesaian malam, voting beserta skill voting,
prioritas kemenangan (Penipu → Vampir + Cassel → Myth → Tim Jahat → Tim Baik → Survivor/Trait) dan perilaku Impostor,
mengikuti "Rangkuman Lengkap Werewolf Simulation Lab". Ini menggantikan batas implementasi v0.14.0 di atas untuk keperluan
bermain; engine simulasi (`app/engine.py`) tidak diubah.

Dua klarifikasi yang di bagian atas dokumen ini masih terbuka sudah dijawab oleh rangkuman dan diikuti mode bermain:
- Penjaga **tidak** memblokir hisapan Vampir (magic) — rangkuman §10.4.
- Sorcerer yang mengetahui Mata-mata lewat ramalan malam pertama **boleh langsung menyerangnya** pada malam itu; rekan lain baru
  tahu keesokan paginya (mulai malam kedua langsung dibagikan) — rangkuman §7.3.

Bagian rangkuman yang tidak tertulis jelas dan pilihan implementasinya dicatat satu per satu di [ASUMSI.md](ASUMSI.md).

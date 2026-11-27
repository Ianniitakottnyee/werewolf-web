# Asumsi & keputusan yang perlu kamu konfirmasi

Instruksi awalmu: jangan mengubah aturan sepihak; bila ada yang ambigu, tandai dan minta klarifikasi. Supaya pekerjaan
tidak berhenti di setiap pertanyaan, bagian yang tidak tertulis jelas di rangkuman kukerjakan dengan **pembacaan paling
natural**, kutandai di sini, dan semuanya mudah diubah (lokasi kode disebut di tiap butir). Cukup balas dengan nomor
butir yang ingin kamu ubah.

Sumber aturan: "Rangkuman Lengkap Werewolf Simulation Lab", `app/roles.py` (angka dasar), `app/skill_catalog.py`
(deskripsi skill), dan perilaku engine lama (`app/engine.py`).

## A. Aturan yang tidak tertulis / ambigu di rangkuman

| # | Topik | Pilihan yang diimplementasikan | Dasar | Lokasi |
|---|---|---|---|---|
| 1 | **Impostor wajib membunuh** | Setelah voting, Impostor yang masih hidup harus membunuh satu pemain. Pemain manusia punya 10 detik; bila tidak memilih, server memilih target sah secara acak. Target tidak boleh sesama Tim Jahat (sudah saling kenal sejak pagi hari pertama), dan Mata-mata yang belum terungkap ditolak (lihat #2). | Rangkuman: "*dapat* membunuh"; engine lama (`resolve_post_voting`) menjadikannya wajib | `room.py` `tick` (fase `post_vote`), `_auto_impostor`; `day.py` `impostor_kill` |
| 2 | **Mata-mata yang belum terungkap** | Serangan Tim Jahat (cakar, sihir, Greed, Ghost, Dukun, Penghasut, perpindahan Bayangan) ke Mata-mata yang belum diungkap Sorcerer **dibatalkan** dan penyerang diberi tahu. Mata-mata tetap muncul di daftar target (supaya hilangnya satu kursi dari daftar tidak membocorkannya). Sorcerer yang sudah meramalnya boleh menyerangnya pada malam yang sama; pada malam 1 rekannya baru tahu besok pagi, mulai malam 2 seluruh Tim Jahat langsung tahu. | Rangkuman §4.8/§7.3 + pesan pembatalan engine lama | `night.py` `EVIL_ATTACK`; `abilities.py` `attack_targets`; `day.py` `spy_shielded` |
| 3 | **Cassel memulihkan HP** | Cassel mengurangi 0,1 (0,2 dengan buff Althea) magic damage dari semua pemain ber-HP > 0,3 dan memulihkan HP sebesar damage yang berhasil dihisap, sebelum damage malam masuk (seperti Vampir). Tidak ada hukuman −0,1 bila tak ada yang dihisap (hukuman itu hanya Vampir). | Rangkuman hanya menulis drain dan "menang saat HP 3"; tanpa pemulihan HP-nya tak pernah naik | `night.py` bagian "Vampir & Cassel memulihkan HP" |
| 4 | **Malam mimpi** | Membatalkan semua aksi non-informasi: serangan, perlindungan, penyembuhan, racun/obat, pengorbanan Victim, kebangkitan Soulweaver, rekrutmen Myth, kutukan Dukun yang sedang berjalan, drain Cassel, dan hukuman Vampir. Jatah pakai skill yang dibatalkan tidak berkurang. Informasi (Pengintaian Mata-mata, Deteksi aktivitas, ramalan, penyelidikan) tetap berjalan. | Rangkuman §4.12, §10.5 (contoh hanya serangan & healing) | `night.py` (`dream`, `INFO_AB`) |
| 5 | **Soulweaver butuh jendela sendiri** | Setelah semua aksi malam terkumpul ada jendela tetap 8 detik. Soulweaver melihat pratinjau siapa yang akan gugur malam ini dan memilih siapa yang dibangkitkan (HP 0,1). Eksekusinya setelah pemeriksaan kematian, jadi Soulweaver yang sendiri tewas malam itu tetap bisa membangkitkan (termasuk dirinya). Jendela selalu 8 detik agar ada/tidaknya Soulweaver tidak terbaca dari durasi malam. | Urutan malam §9.1 (Soulweaver setelah cek kematian) | `room.py` `_finish_collect`, `SOUL_WINDOW`; `night.py` `preview_deaths` |
| 6 | **Klasifikasi buff Althea aktif/pasif per role** | Buff yang memberi tambahan pemakaian skill dianggap *aktif* (harus diaktifkan Althea): Warga Desa Wanita, Penjaga, Penerawang, Penyihir, Pemburu, Dokter, Mata-mata, Victim, Hakim, Dream Maker, Soulweaver, Awakening, Werewolf, Sorcerer, Penghasut, Vampir, Myth, Legend. Sisanya pasif (langsung berlaku). | Rangkuman hanya menyebut Penyihir = aktif dan menjelaskan dua jenisnya | `abilities.py` `ACTIVE_BUFF` |
| 7 | **Jendela skill voting** | Setelah voting ditutup ada jendela "Hasil Sementara" 10 detik dengan total sementara terlihat. Di sini Hakim (sidang khusus), Warga Desa Wanita (override), Penghasut (pembatalan/penyimpanan), dan Survivor (pengalihan) memakai skill-nya. Sidang Hakim memicu putaran voting kedua terbatas pada kandidat (durasi 70% voting, minimal 20 detik). Setelah itu hasil final tampil 7 detik. | Rangkuman menjelaskan efek tiap skill, bukan jendela waktunya (Hakim bertindak setelah semua pilihan awal masuk) | `room.py` `_to_review`, `_after_special`, `_resolve_vote`; `day.py` `special` |
| 8 | **Urutan efek lanjutan** | Perpindahan Bayangan diproses bersama damage (true damage ke host, Bayangan ikut gugur, role yang tampil = role host, sesuai `skill_catalog.py`). Rekrutmen Myth dilakukan setelah Soulweaver dan batal bila target atau Myth gugur malam itu (kecuali target dibangkitkan). | Rangkuman §13: urutan internal efek lanjutan "belum dirinci" | `night.py` |
| 9 | **Pemain mati/dibangkitkan** | Role pemain yang gugur diumumkan ke semua dan tetap publik walau kemudian dibangkitkan. Penyebab kematian (mis. "serangan fisik, pantulan duri") juga diumumkan; rangkuman §9.2 hanya mewajibkan pencatatan, bukan siapa yang boleh melihatnya. | Pilihan tampilan | `room.py` `_resolve_night`, `core.py` `kill` |

## B. Keputusan tampilan, privasi, dan alur (bukan aturan)

| # | Topik | Pilihan |
|---|---|---|
| 10 | **HP pemain lain disembunyikan** sampai permainan selesai (HP awal tiap role berbeda, jadi menampilkannya membocorkan role). Kamu hanya melihat HP-mu; semua HP tampil di layar hasil. |
| 11 | **Surat suara dibuka setelah voting ditutup** (siapa memilih siapa), beserta total suara berbobot per target. Bobot per pemain tidak dikirim, tetapi bisa disimpulkan dari total. Alternatif: voting anonim penuh. |
| 12 | **Pemain yang tidak beraksi**: aksi malam dilewati; di voting dihitung "tidak memilih" (abstain). Pemain yang menutup tab tidak otomatis diganti bot (ditandai terputus setelah 30 detik tanpa sinyal). Pemain yang menekan "Keluar" saat permainan berjalan digantikan bot di kursinya. |
| 13 | **Kanal chat**: *Semua* (siang, pemain hidup), *Tim Jahat* (malam, setelah saling kenal di pagi hari pertama), *Arwah* (pemain mati). Dibatasi laju kirim pesan. |
| 14 | **Anti-buntu**: 6 hari berturut-turut tanpa perubahan jumlah pemain hidup → seri. |
| 15 | **Timer**: preset Cepat 30/60/30, Normal 45/120/45, Santai 75/240/75 detik (malam/diskusi/voting). Jendela tetap (tidak bergantung preset): pagi 6 dtk, Soulweaver 8 dtk, hasil sementara 10 dtk, hasil final 7 dtk, pasca-voting 10 dtk. Jendela Soulweaver dan pasca-voting selalu ada walau role itu tidak ada, supaya durasi tidak membocorkan role. Host memilih preset di lobi. |
| 16 | **Komposisi acak**: Penerawang + 5 Tim Baik, Sorcerer + 2 Tim Jahat, 2 netral; tanpa role ganda. Legend tidak pernah dibagikan di awal (hanya hasil rekrutmen Myth), jadi dari 30 role yang tampil di Daftar Role, 29 bisa dibagikan. |
| 17 | **Bot** hanya heuristik sederhana (bukan AI strategis): aksi acak yang sah dengan sedikit preferensi (mis. tidak menyerang rekan, memilih yang dicurigai), chat template pendek. Bot hanya memakai informasi yang sah bagi kursinya; ini diuji (menukar rahasia pemain yang tidak ia ketahui tidak mengubah keputusannya). |
| 18 | **Identitas rekan Tim Jahat dibekukan** pada pagi pertama: bila rekan kelak direkrut Myth, tampilan rekan di layar Tim Jahat tidak berubah (agar rekrutmen tidak bocor). |
| 19 | **Sesi**: tanpa akun. Token pemain disimpan di browser (localStorage) sehingga bisa kembali ke ruang yang sama; ruang kosong dibersihkan otomatis (lobi 30 menit, permainan 45 menit, selesai 20 menit tanpa aktivitas). State hanya di memori server: restart server menghapus semua ruang. |

## C. Kebocoran informasi yang ditemukan dan sudah diperbaiki lewat pengujian

Pengujian "non-interferensi" menukar rahasia dua pemain yang tidak boleh diketahui seorang pemain (role, HP, bobot suara,
status) lalu memastikan tampilan pemain itu **tidak berubah sedikit pun**. Dari situ ditemukan dan diperbaiki:

1. Bobot suara per pemain terlihat di rincian voting → kini tidak dikirim.
2. Mata-mata yang tidak ada di daftar target Tim Jahat/Impostor membocorkan identitasnya → kini tetap ada di daftar dan serangannya dibatalkan saat penyelesaian (#2).
3. Daftar rekan Tim Jahat berubah setelah rekan direkrut Myth → roster dibekukan (#18).
4. Input klien yang cacat (flags/kursi bukan angka) menghasilkan error 500 → kini selalu 400 berpesan jelas.
5. Skill warisan Awakening: server menolak aksi yang ia tawarkan sendiri → pilihan lain kini terkunci di UI.
6. Bot Awakening mengirim lebih dari satu skill warisan dalam semalam (ditolak server) → bot kini hanya mengirim satu.

## D. Batas yang perlu diketahui

- Lingkungan pengembangan tanpa internet: **FastAPI tidak terpasang**, jadi `app/main.py` (yang memasang mode bermain lewat
  `app.mount("/api/play", play_app)`) belum dijalankan; server mandiri `app.play.asgi:app` (Starlette + Uvicorn) sudah diuji
  penuh, termasuk lewat HTTP sungguhan.
- Frontend dibangun dengan esbuild (`npm run build:local`); konfigurasi Vite disediakan tetapi belum dijalankan.
  Pemeriksaan tipe TypeScript dijalankan dengan stub tipe React.
- Font (Baloo 2) dimuat dari Google Fonts; tanpa internet tampil dengan font sistem.
- Satu proses = satu server. Cocok untuk puluhan ruang; skala lebih besar butuh penyimpanan bersama (Redis/DB).

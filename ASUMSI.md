# Asumsi & keputusan yang perlu kamu konfirmasi

Instruksi awalmu: jangan mengubah aturan sepihak; bila ada yang ambigu, tandai dan minta klarifikasi. Supaya pekerjaan
tidak berhenti di setiap pertanyaan, bagian yang tidak tertulis jelas di rangkuman kukerjakan dengan **pembacaan paling
natural**, kutandai di sini, dan semuanya mudah diubah (lokasi kode disebut di tiap butir). Cukup balas dengan nomor
butir yang ingin kamu ubah. Butir #20 dst. (bagian E) adalah keputusan putaran pembaruan 0.15.0 (hasil uji coba bermainmu, 28 Nov – 1 Des).

Sumber aturan: "Rangkuman Lengkap Werewolf Simulation Lab", `app/roles.py` (angka dasar), `app/skill_catalog.py`
(deskripsi skill), dan perilaku engine lama (`app/engine.py`).

## A. Aturan yang tidak tertulis / ambigu di rangkuman

| # | Topik | Pilihan yang diimplementasikan | Dasar | Lokasi |
|---|---|---|---|---|
| 1 | **Impostor boleh membunuh (opsional)** | Setelah voting, Impostor yang masih hidup *boleh* membunuh satu pemain. Pemain manusia punya 10 detik; bila tidak memilih, **tidak ada yang dibunuh** (tidak ada target otomatis). Target bukan sekutunya (roster Tim Jahat, termasuk Mata-mata penyusup yang belum terungkap). Setelah membunuh, namanya tampil **merah** bagi semua pemain (buff Althea: pembunuhan itu tidak mengungkapnya). | Permintaanmu 28 Nov (opsional + nama merah); sebelumnya wajib mengikuti engine lama | `day.py` `impostor_kill`, `impostor_targets`; `room.py` fase `post_vote`; `views.py` `exposed` |
| 2 | **Mata-mata menyamar sebagai rekan Tim Jahat** | Sejak pagi pertama Tim Jahat melihat Mata-mata sebagai rekan dengan **role Tim Jahat palsu** (diacak sesuai seed game dari role jahat yang tidak ada di permainan), boleh membaca dan mengirim chat Tim Jahat secara anonim, dan kunjungannya tampil sebagai tanda serangan biasa. **Malam 1 semua pemain, termasuk Mata-mata, masih bisa diserang**; mulai malam 2 Tim Jahat tidak menyerang rekan (roster yang dibekukan, termasuk Mata-mata) sampai Sorcerer mengungkapnya. Sorcerer yang meramal Mata-mata pada malam 1 boleh langsung menyerangnya; rekannya baru tahu besok pagi (saat itu tidak ada rekan palsu), mulai malam 2 seluruh Tim Jahat langsung tahu. Setelah terungkap ia tampil sebagai dirinya, boleh diserang, dan tidak lagi bisa membaca/mengirim chat Tim Jahat. | Permintaanmu 28 Nov + rangkuman §4.8/§7.3 (menggantikan perisai lama "serangan ke Mata-mata dibatalkan") | `night.py` pembentukan roster pagi 1 (`spy_fake`); `abilities.py` `attack_targets`, `expose_spy`, `_spy_reveal`; `room.py` kanal chat |
| 3 | **Cassel memulihkan HP** | Cassel menghisap 0,1 (0,2 dengan buff Althea) magic damage dari semua pemain ber-HP **> 0,3** (yang ≤ 0,3 tidak terpengaruh) dan memulihkan HP sebesar damage yang berhasil dihisap, sebelum damage malam masuk (seperti Vampir). Tidak ada hukuman −0,1 bila tak ada yang dihisap (hukuman itu hanya Vampir). Skill aktif *Pemulihan Massal*: lihat #25. | Rangkuman hanya menulis drain dan "menang saat HP 3"; batas > 0,3 dari keputusanmu 28 Nov | `night.py` bagian "Vampir & Cassel memulihkan HP" dan loop drain Cassel |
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
| 19 | **Sesi & penyimpanan**: tanpa akun. Token pemain disimpan di browser (localStorage) sehingga bisa kembali ke ruang yang sama; ruang kosong dibersihkan otomatis (lobi 30 menit, permainan 45 menit, selesai 20 menit tanpa aktivitas). State ruang hanya di memori server: restart server menghapus semua ruang yang sedang berjalan. **Riwayat pertandingan yang sudah selesai** disimpan di SQLite (`WEREWOLF_DB`, bawaan `backend/data/werewolf.db`) per id acak perangkat; token sesi tidak ikut disimpan (lihat #37). |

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

## E. Putaran pembaruan 0.15.0 (hasil uji coba bermain, 28 Nov – 1 Des)

Semua perubahan aturannya tercatat di **Daftar Role → Patch Notes** dalam game (`backend/app/play/patch_notes.json`). Di bawah ini
hanya bagian yang kuputuskan sendiri karena tidak kamu jelaskan sampai detail. Balas dengan nomor butir yang ingin kamu ubah.

| # | Topik | Pilihan yang diimplementasikan | Lokasi |
|---|---|---|---|
| 20 | **Bayangan setelah berpindah** | Publik melihat kematian \"tercabik\" dengan role tubuh yang diambil alih; Tim Jahat tetap melihat Bayangan dan tahu ke tubuh siapa ia berpindah. Akibatnya pagi hari memuat **dua baris kematian** (host dan Bayangan), keduanya dicatat di kronologi. | `night.py` (perpindahan), `views.py` (`allies`) |
| 21 | **Tim Jahat melihat tiga \"rekan\"** | Karena Mata-mata tampil sebagai rekan, tiap anggota Tim Jahat melihat 2 rekan asli + 1 rekan palsu. Karena komposisi Tim Jahat selalu 3 orang, pemain jeli bisa menyimpulkan bahwa rekan ketiga itu (atau salah satunya) adalah penyusup. Alternatif: tampilkan hanya rekan asli. | `night.py` roster pagi 1 |
| 22 | **Survivor: imunitas malam** | Pasif: lolos dari satu kematian di malam hari (termasuk true damage) dengan HP tersisa 0,1; penyerang melihat \"Penyerangan gagal!\", Survivor melihat \"Kamu diserang! Waspadalah!\". Buff Althea **menambah** satu imunitas (tidak menggantikan). | `night.py` (`immune`), `abilities.py` |
| 23 | **Kartu peran di lobi** | Pilihanmu rahasia. Peluang 90% (`CARD_CHANCE`) mendapat peran itu; belum dibatasi jumlah pemakaian. Legend tidak bisa dipilih (hanya lewat rekrutmen Myth). Bila perannya tidak ada di komposisi, satu peran lain di faksi yang sama (bukan Penerawang/Sorcerer dan bukan hasil kartu pemain lain) diganti olehnya. Kegagalan (10%) memakai pembagian acak biasa. | `room.py` `_deal`, `CARD_CHANCE`, `DEALABLE` |
| 24 | **Layar peran + suara pembuka** | Fase baru `intro` (10 detik) sebelum malam 1; waktu malam 1 tidak terpotong. Suara \"malam telah tiba, silakan pejamkan mata\" diputar saat malam 1 mulai **hanya bila** berkas `malam_tiba.mp3/ogg/wav` ada (lihat AUDIO.md); tanpa berkas, dilewati diam-diam. | `room.py` `INTRO_SECONDS`; `frontend/src/audio.ts`, `game/Game.tsx` |
| 25 | **Pemulihan Massal Cassel** | Skill aktif **1× seumur game**. Saat malam diselesaikan (setelah Obat): semua pemain hidup lain dipulihkan ke HP **maksimal**; Cassel pulih 0,1 × jumlah pemain yang sudah tereliminasi (tidak melebihi HP maksimalnya, maksimal 3,0). Bisa dibatalkan Dream Maker (jatah tidak berkurang). | `abilities.py` `mass_heal`; `night.py` blok `mass` |
| 26 | **Kutukan Dukun** | Kutukan dipasang **opsional** lewat centang saat menyerang (tanpa centang tidak ada kutukan; sebelumnya tetap jalan). Aktif mulai malam berikutnya, memberi damage tiap malam, tidak menumpuk pada target yang sudah terkutuk. Aksi *Kutukan Aktif* (`curse_hold`) menahan kutukan pada target malam itu (bawaan: lanjut) — mis. pada Thorn saat Dukun sekarat agar tidak memantul. Bila Dukun gugur, kutukannya berlaku **sekali lagi** malam berikutnya lalu berhenti. | `abilities.py` `curse_hold`; `night.py` |
| 27 | **Legend saling kenal** | Begitu rekrutmen Myth selesai diproses, Legend baru, Legend lain, dan Myth langsung saling mengenal di malam itu juga (berlaku juga lewat Althea). | `night.py` rekrutmen; `abilities.py` `myth_team_share`, `althea_share_new_legend` |
| 28 | **Trait yang sudah membunuh** | \"Bergabung dengan Tim Jahat\" = **kemenangan bersama** saja: ia ikut menang bila Tim Jahat menang (walau Trait sudah mati), tidak dihitung dalam jumlah Tim Jahat, tidak menghalangi kemenangan mereka, dan tetap dianggap netral pengganggu. Tidak ada berbagi informasi/chat dengan Tim Jahat. Trait yang dieksekusi lewat voting tidak ikut menang. Trait yang belum membunuh tetap penumpang Tim Baik. | `core.py` penentuan pemenang |
| 29 | **Trait & Survivor** | Bila keduanya ada, saling tahu role sejak awal; Trait tidak bisa membunuh Survivor (dikeluarkan dari daftar target). | `core.py` `acquainted`; `abilities.py` |
| 30 | **Jatah vote < 1** | Menu voting dikunci (dengan alasan) untuk pemain berjatah vote 0 (Myth, Trait, dan Althea yang sudah menempel), kecuali ia masih punya vote tambahan dari Althea; server juga menolak suara dari jatah 0. | `day.py` |
| 31 | **Althea & Ghost** | (a) Althea yang menempel pada Ghost ikut gugur bila Ghost gugur; (b) **khusus host Ghost**, buff Althea tetap berlaku di wujud arwah, juga bila Althea gugur lebih dulu; (c) buff baru: Ghost boleh bunuh diri 1× agar langsung menjadi arwah dan menyerang di malam yang sama. Untuk role host lain perilaku lama dipertahankan (buff yang belum dipakai hangus saat Althea gugur, sesuai RULEBOOK) — beri tahu bila ingin \"buff tetap berlaku\" diberlakukan ke semua role. | `abilities.py` `ghost_suicide`; `night.py`; `core.py` |
| 32 | **Aksi \"tekan foto\"** | Peran pembunuh, Mata-mata, Pemburu, Penghisap, dan Impostor memilih target dengan menekan foto. Bila aksi hanya butuh satu target tanpa opsi tambahan, tekanan **langsung terkirim**; menekan foto lain mengganti pilihan; tombol \"Batalkan\" = lewati. Aksi lain (ramalan, perlindungan, dst.) tetap pilih + Konfirmasi. | `abilities.py` `TAP_ABS`; `frontend/src/game/tap.ts`, `Game.tsx` |
| 33 | **Tanda penyerang** | Hanya dikirim server ke Tim Jahat (lingkaran merah muda bernomor kursi di foto target), mulai malam 2, termasuk tandamu sendiri. Kunjungan Mata-mata tampil identik dengan serangan; teks \"[mata-mata] beraksi dianggap menyerang tim sekutu\" dihapus. | `views.py` `night_marks`, `abilities.py` `MARK_ABS` |
| 34 | **\"Layout voting dibalik\"** | Kata-kata asli permintaan ini tidak ikut terbawa saat percakapan diringkas, jadi aku **menafsirkannya** begini: memilih dengan menekan foto (strip \"VOTE\" di foto yang kamu pilih), dan saat \"Hasil Sementara\" kartu **berputar** (flip) membuka jumlah suara + nomor kursi para pemilih (kebalikan dari tanda penyerang malam). Bila maksudmu lain (mis. urutan kolom kiri/kanan dibalik), tinggal bilang. | `frontend/src/game/Game.tsx`, `PlayerCard.tsx`, `style.css` |
| 35 | **Log Aksi pribadi** | Menu ⚡ → tab *Log Aksi*: semua aksimu, efek pasif yang menimpamu, dan pilihan voting, dikelompokkan per tahap (maks. 250 baris terakhir). Hanya terlihat olehmu. | `views.py` `actions`; `frontend/src/game/ActionSheet.tsx` |
| 36 | **Kronologi & linimasa** | Disimpan lengkap setelah game selesai (siapa melakukan apa, kapan; voting; penyembuhan; kematian + penyebab). Pemain hanya melihatnya **setelah** game selesai (di layar hasil dan Riwayat). | `core.py` linimasa; `views.py` `chronicle` |
| 37 | **Riwayat pertandingan** | SQLite stdlib, per id acak perangkat (bukan akun); menyimpan 2.000 pertandingan terbaru. Hanya pemilik id yang bisa membacanya: daftar kosong bila id tidak valid, rincian milik orang lain → 404. Game yang dihentikan karena galat server tercatat sebagai seri \"Permainan Dihentikan\". | `store.py`; `api.py` `/history` |
| 38 | **Patch Notes & Lore** | Waktu pada Patch Notes adalah perkiraan saat tiap perubahan dikerjakan (WIB) — ubah di `patch_notes.json`. Isi Lore dan relasi antar role diurai dari dokumen lore-mu apa adanya (`lore_data.json`). | `catalog.py`; `patch_notes.json`, `lore_data.json` |
| 39 | **Daftar isyarat audio** | Hanya daftar (belum ada berkas suara). Satu-satunya isyarat yang sudah terhubung di game adalah `malam_tiba`. | `AUDIO.md`; `frontend/src/audio.ts` |

### Batas tambahan (putaran ini)

- Frontend dites di Chromium (Playwright) pada layar 390×844 dan 360×640 dengan server sungguhan; belum dites di perangkat fisik.
- Lingkungan pengembangan tanpa internet (paket tidak bisa dipasang): pemeriksaan tipe TypeScript memakai stub tipe React,
  bukan paket `@types/react` asli. Bila `npm run build` di komputermu menampilkan galat tipe, kabari aku dan kuperbaiki.

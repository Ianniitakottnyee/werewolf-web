# Daftar perubahan v0.15.0 — lokasi berkas yang berubah / baru

Semua jalur relatif terhadap folder proyek `werewolf-web/`. **UBAH** = berkas lama yang diubah, **BARU** = berkas baru.
Ada dua cara memasangnya:

1. **ZIP patch** (`werewolf-web-patch-v0.15.0.zip`): hanya berisi berkas di daftar ini (57 berkas), dengan susunan folder yang
   sama dan tanpa folder pembungkus. Ekstrak langsung ke dalam folder proyekmu (folder yang berisi `backend/` dan `frontend/`),
   lalu pilih *timpa / replace*. Tidak ada berkas yang dihapus atau dipindah. Kalau mau memasang manual, salin berkas satu per satu
   sesuai tabel di bawah.
2. **ZIP penuh** (`werewolf-web-v0.15.0.zip`): seluruh proyek di dalam folder `werewolf-web/`, tinggal ekstrak.

Setelah memasang:

```bash
cd backend
python -m pytest -q                       # 322 tes lulus (± 1 menit)
uvicorn app.play.asgi:app --host 0.0.0.0 --port 8000
```

`frontend/dist/` sudah dibangun ulang dan ikut di dalam patch, jadi **tidak perlu Node** untuk menjalankan. Bila kamu mengubah
sumber frontend: `cd frontend && NODE_TOOLS="$PWD/node_modules" npm run build:local`. Riwayat pertandingan disimpan di
`backend/data/werewolf.db` (dibuat otomatis; lokasi bisa diganti dengan variabel lingkungan `WEREWOLF_DB`).

## 1. Backend — aturan, data, API (`backend/app/play/`)

| Berkas | Status | Isi perubahan |
|---|---|---|
| `backend/app/play/core.py` | UBAH | Linimasa lengkap; Trait yang sudah membunuh ikut menang bersama Tim Jahat; Trait & Survivor saling mengenal; penentuan pemenang; Mata-mata penyusup (`spy_fake`); skill aktif Cassel |
| `backend/app/play/abilities.py` | UBAH | Daftar aksi "tekan foto" (`TAP_ABS`) & tanda penyerang (`MARK_ABS`); Pemulihan Massal Cassel; Kutukan Aktif Dukun; bunuh diri Ghost (buff Althea); Trait tak bisa membunuh Survivor; Althea terlihat host/timnya; pengungkapan Mata-mata; Impostor opsional |
| `backend/app/play/night.py` | UBAH | Urutan malam: kutukan Dukun (opsional, bisa ditahan, sekali lagi setelah Dukun gugur), Pemulihan Massal, imunitas Survivor, Ghost bunuh diri, Legend saling kenal, ramuan Penyihir siap malam berikutnya, roster pagi 1 + rekan palsu Mata-mata, Bayangan tetap terlihat, catatan kronologi |
| `backend/app/play/day.py` | UBAH | Voting: menu terkunci bila jatah vote < 1; Penghasut membatalkan tanpa pemungutan ulang; Impostor opsional (tanpa target otomatis) |
| `backend/app/play/room.py` | UBAH | Fase `intro` (layar peran, 10 dtk); kartu peran lobi (peluang 90%); chat Mata-mata penyusup; riwayat disimpan saat game selesai/dihentikan |
| `backend/app/play/views.py` | UBAH | Tampilan per pemain: `night_marks` (hanya Tim Jahat), `actions` (Log Aksi pribadi), `exposed` (nama merah Impostor), `chronicle`, `voting.votes`, `me.card`, tanda 'Rekan' untuk rekan palsu |
| `backend/app/play/bots.py` | UBAH | Bot memakai aksi baru (Pemulihan Massal, Kutukan Aktif, bunuh diri Ghost, Impostor opsional) |
| `backend/app/play/catalog.py` | UBAH | Melayani Patch Notes & Lore (dengan validasi isinya); teks aturan Trait setelah membunuh, Pemulihan Massal, dan jatah vote 0 |
| `backend/app/play/api.py` | UBAH | Endpoint `GET /api/play/history`, `GET /api/play/history/{id}`, `GET /api/play/lore`; id perangkat `client` saat buat/gabung; hook penyimpanan riwayat |
| `backend/app/play/meta_data.json` | UBAH | Teks kartu role & aturan yang diperbarui |
| `backend/app/play/messages.py` | BARU | Teks pengumuman kematian/kejadian unik per penyebab (dari dokumen "Pesan Kematian") |
| `backend/app/play/store.py` | BARU | Riwayat pertandingan: SQLite stdlib per id perangkat, pemangkasan, token tidak pernah disimpan |
| `backend/app/play/patch_notes.json` | BARU | Isi tab Patch Notes (versi 0.15.0, 16 entri: jenis buff/nerf/penyesuaian/revamp, waktu, [sebelum] → [sesudah]) |
| `backend/app/play/lore_data.json` | BARU | Cerita, lore tiap role, dan relasi antar role untuk halaman Lore |

## 2. Pengujian (`backend/tests/`)

| Berkas | Status | Isi |
|---|---|---|
| `backend/tests/conftest.py` | BARU | Database riwayat selalu berkas sementara |
| `backend/tests/test_play_history.py` | BARU | Riwayat SQLite, hak akses per id perangkat, pemangkasan, Patch Notes & Lore |
| `backend/tests/test_play_playtest.py` | BARU | Semua aturan hasil uji coba bermain (58 tes) |
| `backend/tests/play_helpers.py` | UBAH | Pembantu tes: `start_game(skip_intro=True)` melewati layar peran 10 detik; pembacaan role Bayangan yang menyamar (`cover_role`); Mata-mata penyusup membaca chat anonim; `ghost_suicide` masuk daftar aksi khusus Tim Jahat |
| `backend/tests/test_play_day.py` | UBAH | Impostor opsional (boleh membunuh Mata-mata malam 1), Penghasut membatalkan tanpa voting ulang, menu vote ditolak server bila jatah 0, Trait + Althea mendapat 1 vote |
| `backend/tests/test_play_night.py` | UBAH | Mata-mata bisa diserang di malam 1 lalu menyusup ke daftar Tim Jahat dengan role palsu; hasil ramalan Penerawang atas Mata-mata; ramuan Penyihir baru bisa dipakai malam berikutnya |
| `backend/tests/test_play_views.py` | UBAH | Althea & host saling melihat; Althea pada host jahat terlihat seluruh Tim Jahat (tanpa ikut chat); Althea pada tim Myth terlihat Myth & Legend |
| `backend/tests/test_play_http.py` | UBAH | Tes baru `test_history_and_lore_endpoints_over_http` (riwayat per id perangkat, kode galat 400/404, Lore, Patch Notes) |

## 3. Frontend — sumber (`frontend/src/`)

| Berkas | Status | Isi perubahan |
|---|---|---|
| `frontend/src/game/Game.tsx` | UBAH | Alur tekan-foto (kirim instan, ganti target, batalkan), layar peran, judul fase kilat, animasi gugur/efek aksi, strip & tanda di kartu, voting flip, isyarat audio |
| `frontend/src/game/ActionSheet.tsx` | UBAH | Panel Aksi ringkas di kolom tengah + tab **Log Aksi** |
| `frontend/src/game/PlayerCard.tsx` | UBAH | Kartu dibungkus `.cell` (jarak antar foto), tanda penyerang merah muda, strip "BUNUH"/"VOTE"/"INTAI", lencana pemilih, efek, nama merah, tag rekan biru |
| `frontend/src/game/Scene.tsx` | UBAH | Langit malam/siang dengan peralihan halus (crossfade, bulan/matahari terbit) |
| `frontend/src/game/Feed.tsx` | UBAH | Gelembung chat muncul dengan animasi pop |
| `frontend/src/game/InfoSheet.tsx` | UBAH | Bantuan fase `intro`, sakelar suara, tautan Lore |
| `frontend/src/game/draft.ts` | UBAH | Prompt tekan-foto yang sudah terkirim tetap bisa diganti |
| `frontend/src/game/tap.ts` | BARU | Teks strip & efek singkat untuk aksi tekan-foto |
| `frontend/src/audio.ts` | BARU | Isyarat audio opsional (dilewati bila berkas tidak ada) |
| `frontend/src/pages/Roles.tsx` | UBAH | Tab **Patch Notes** (▲ hijau, ▼ merah, ~ abu-abu, ► ungu; saring per jenis/role) + lencana perubahan di daftar role |
| `frontend/src/pages/Lore.tsx` | BARU | Halaman Lore (cerita, lore role, relasi) |
| `frontend/src/pages/History.tsx` | BARU | Riwayat pertandingan + rincian |
| `frontend/src/pages/Result.tsx` | UBAH | Animasi menang/kalah/seri, kronologi lengkap |
| `frontend/src/pages/Lobby.tsx` | UBAH | Kartu Peran |
| `frontend/src/pages/Room.tsx` | UBAH | Meneruskan kursi pemain ke layar hasil |
| `frontend/src/pages/Home.tsx`, `Start.tsx`, `Join.tsx` | UBAH | Menu Lore & Riwayat; id perangkat dikirim saat buat/gabung ruang |
| `frontend/src/main.tsx`, `router.ts` | UBAH | Rute `#/lore`, `#/lore/<Role>`, `#/history`, `#/history/<id>` |
| `frontend/src/api.ts`, `session.ts`, `types.ts` | UBAH | Klien riwayat/lore, id perangkat & sakelar suara, kontrak data baru |
| `frontend/src/style.css` | UBAH | Semua gaya baru (kartu berjarak, dock aksi, animasi, Patch Notes, Lore, Riwayat, hasil, lobi) |
| `frontend/scripts/build-local.mjs` | UBAH | Menyalin isi `public/` ke `dist/` |
| `frontend/public/audio/LETAKKAN-AUDIO-DI-SINI.txt` | BARU | Penanda folder tujuan berkas audio |

## 4. Hasil build frontend (`frontend/dist/`)

| Berkas | Status |
|---|---|
| `frontend/dist/assets/app.js` | UBAH |
| `frontend/dist/assets/app.css` | UBAH |
| `frontend/dist/audio/LETAKKAN-AUDIO-DI-SINI.txt` | BARU |

`frontend/dist/index.html` tidak berubah (isinya sama dengan versi lama), jadi tidak ikut patch.

## 5. Dokumen

| Berkas | Status | Isi |
|---|---|---|
| `CHANGES.md` | BARU | Dokumen ini |
| `AUDIO.md` | BARU | Daftar isyarat audio (hanya daftar; belum ada berkas suara) |
| `ASUMSI.md` | UBAH | Butir #1–3 dan #19 diperbarui; bagian **E** (butir #20–39) berisi keputusan putaran ini — **mohon dicek**, terutama #34 ("voting dibalik") |
| `RULEBOOK.md` | UBAH | Aturan Althea/Ghost, Mata-mata, dan ringkasan aturan v0.15 |
| `README.md` | UBAH | Fitur baru, `WEREWOLF_DB`, id perangkat, audio, jumlah tes (322) |
| `frontend/README.md` | UBAH | Struktur baru, alur tekan-foto |

## Peta permintaan → tempat mengubahnya

| Permintaan | Berkas utama |
|---|---|
| Linimasa lengkap setelah game + riwayat (boleh DB) | `core.py` (linimasa), `views.py` (`chronicle`), `store.py`, `api.py`, `pages/Result.tsx`, `pages/History.tsx` |
| Cassel: batas drain + skill aktif Pemulihan Massal | `night.py` (loop drain & blok `mass`), `abilities.py` (`mass_heal`) |
| Transisi siklus hari yang halus | `game/Scene.tsx`, `game/Game.tsx` (`phase-flash`), `style.css` |
| Pesan kematian unik | `messages.py` |
| Menu Lore + relasi role | `lore_data.json`, `catalog.py`, `pages/Lore.tsx` |
| Impostor opsional + nama merah | `day.py` (`impostor_kill`), `views.py` (`exposed`), `game/PlayerCard.tsx` |
| Animasi aksi per role | `game/tap.ts` (`fxOf`, `FX_ICON`), `game/PlayerCard.tsx`, `style.css` (`.fx-*`) |
| Tampilan voting (tafsiran "dibalik") | `game/Game.tsx` (`voteMap`), `game/PlayerCard.tsx` (`voters`, `flip`), `style.css` |
| Log Aksi pribadi di menu ⚡ | `views.py` (`actions`), `game/ActionSheet.tsx` (`ActionLog`) |
| Mata-mata tampil sebagai rekan palsu + chat anonim | `night.py` (roster pagi 1), `abilities.py` (`expose_spy`), `room.py`, `views.py` |
| Penghasut: batal tanpa voting ulang | `day.py` |
| Menu riwayat pertandingan | `store.py`, `api.py`, `pages/History.tsx`, `session.ts` (`clientId`) |
| Animasi gelembung chat | `game/Feed.tsx`, `style.css` (`.feed.live`) |
| Daftar audio masa depan | `AUDIO.md`, `audio.ts` |
| Althea terlihat oleh host/tim; Althea & Ghost | `abilities.py`, `night.py`, `core.py` |
| Tekan foto + tanda penyerang hanya untuk Tim Jahat | `abilities.py` (`TAP_ABS`, `MARK_ABS`), `views.py` (`night_marks`), `game/*` |
| Jarak antar foto pemain | `game/PlayerCard.tsx` (`.cell`), `style.css` (`.cell`) |
| Ramuan Penyihir siap malam berikutnya | `abilities.py`, `night.py` |
| Patch Notes di Daftar Peran | `patch_notes.json`, `catalog.py`, `pages/Roles.tsx` |
| Bayangan tetap terlihat sebagai jahat | `views.py`, `night.py` |
| Survivor imunitas malam | `night.py` (`immune`) |
| Animasi menang/kalah/seri | `pages/Result.tsx` (`Celebration`), `style.css` (`.celebrate`) |
| Layar peran + suara pembuka | `room.py` (`intro`), `game/Game.tsx` (`IntroOverlay`), `audio.ts` |
| Kartu peran di lobi | `room.py` (`_deal`), `pages/Lobby.tsx` |
| Legend saling kenal; kutukan Dukun; Trait/Survivor | `night.py`, `abilities.py`, `core.py`, `day.py` |
| Menu voting nonaktif bila jatah vote < 1 | `day.py` |

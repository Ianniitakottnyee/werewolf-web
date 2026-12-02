# Werewolf — Web Multiplayer 11 Pemain

Dua bagian dalam satu proyek:

1. **Mode bermain** (`backend/app/play`, `frontend/`) — game Werewolf 11 pemain berbasis web untuk dimainkan bersama teman.
   Slot kosong bisa diisi bot. Seluruh 30 role dan aturan "Rangkuman Lengkap Werewolf Simulation Lab" diimplementasikan di server.
2. **Simulation Lab v0.14.0** (`backend/app/engine.py`, `models.py`, ...) — fondasi engine simulasi yang sudah ada;
   dipertahankan apa adanya. Penjelasannya ada di bagian paling bawah.

Hal yang perlu kamu putuskan/konfirmasi ada di **[ASUMSI.md](ASUMSI.md)** (aturan yang ambigu, pilihan tampilan, batas teknis).

## Isi mode bermain

| Halaman | Isi |
|---|---|
| Beranda | Tombol **Mulai**, **Daftar Role**, **Lore**, **Riwayat Pertandingan**, **Aturan Game** |
| Lobi | 11 slot, tautan undangan, isi sisa slot dengan bot, pilihan kecepatan (Cepat/Normal/Santai), **Kartu Peran** (pilih peran yang kamu inginkan; peluang 90%, belum dibatasi jumlah pemakaian), tombol mulai (khusus host), keluarkan pemain |
| Daftar Role | 30 role: tim, atribut (HP, vote), skill singkat; kondisi menang tiap role netral ada di deskripsinya. Tab **Patch Notes**: ▲ buff (hijau), ▼ nerf (merah), ~ penyesuaian (abu-abu), ► revamp (ungu) — lengkap dengan waktu, deskripsi singkat, dan `[sebelum] → [sesudah]`; bisa disaring per jenis dan per role |
| Lore | Cerita dunia dan lore tiap role beserta relasinya dengan role lain (arah relasi dijelaskan di halaman itu) |
| Riwayat | Pertandingan yang pernah kamu ikuti di perangkat ini (tersimpan di SQLite server) + rincian: peran semua pemain, kronologi, dan linimasa lengkap setelah game selesai |
| Aturan Game | Kondisi menang Tim Baik & Tim Jahat, siklus game, aturan voting, tips |
| Permainan | Tampilan seperti contoh: latar malam/siang (peralihan langit halus + judul fase), tab hari, banner fase + hitung mundur, bar tim, kartu pemain kiri/kanan berjarak dengan lencana kursi, chat (gelembung muncul dengan animasi), bilah ketik. Sebelum malam pertama ada **layar peran** (peran, faksi, siapa yang kamu kenal) lalu suara pembuka bila berkasnya ada. Aksi dengan **menekan foto pemain** (peran pembunuh, Pemburu, Penghisap, Mata-mata, Impostor): strip merah muda "BUNUH" di foto target; tanda penyerang (lingkaran merah muda bernomor kursi) hanya terlihat Tim Jahat mulai malam 2. Voting: ketuk foto → strip "VOTE"; saat hasil sementara kartu berputar membuka lencana pemilih. Tombol ⚡ membuka panel **Aksi** dan tab **Log Aksi** (catatan pribadi semua aksimu) |
| Hasil | Animasi menang/kalah/seri, pemenang, peran & HP semua pemain, kronologi lengkap, tombol **Kembali ke Lobi** (main lagi dengan ruang yang sama) |

Cara kerja singkat: server memegang semua state dan aturan; setiap pemain hanya menerima **tampilan miliknya sendiri**
(role, aksi yang boleh dipilih, hasil investigasi, catatan) sehingga rahasia tidak pernah sampai ke browser pemain lain.

## Menjalankan

Kebutuhan: Python 3.11+ (diuji di 3.13) dan Node 20.19+ (hanya untuk membangun frontend).

```bash
# 1) backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2) frontend (hasil build disajikan oleh backend)
cd ../frontend
npm install
npm run build            # bila bermasalah: NODE_TOOLS="$PWD/node_modules" npm run build:local
cd ../backend

# 3) jalankan game
uvicorn app.play.asgi:app --host 0.0.0.0 --port 8000
```

Buka `http://<alamat-server>:8000`. Folder `frontend/dist` sudah ikut dalam proyek, jadi langkah 2 boleh dilewati
bila kamu tidak mengubah frontend.

**Bermain bersama teman.** Tautan undangan dibentuk dari alamat yang sedang kamu buka, jadi buka situs lewat alamat yang
bisa dijangkau teman (IP jaringan lokal seperti `http://192.168.1.20:8000`, domain, atau tunnel seperti Cloudflare Tunnel/ngrok) —
bukan `localhost`. Teman cukup membuka tautan, mengisi nama, lalu masuk ke slot kosong. Tanpa akun: token pemain disimpan di
browser sehingga bisa kembali ke ruang yang sama setelah refresh.

Pengembangan frontend dengan hot reload: jalankan backend di port 8000 dan `npm run dev` di `frontend/` (port 5173, `/api` di-proxy).
Detail frontend: [frontend/README.md](frontend/README.md).

Variabel lingkungan: `WEREWOLF_DIST` (folder frontend yang disajikan, bawaan `frontend/dist`), `WEREWOLF_DB` (berkas SQLite untuk
riwayat pertandingan, bawaan `backend/data/werewolf.db`; dibuat otomatis), dan `WEREWOLF_TIME_SCALE`
(khusus pengujian/demo: mempercepat jam permainan, mis. `6` = 6× lebih cepat; jangan diset saat bermain sungguhan).

**Riwayat pertandingan.** Tanpa akun: browser membuat id acak perangkat (disimpan di localStorage, dikirim sebagai `client`
saat membuat/bergabung ke ruang). Server menyimpan hasil tiap game yang selesai (peran, kronologi, linimasa) per id itu;
token sesi tidak pernah ikut disimpan. Hanya pemilik id yang bisa membaca riwayatnya (`GET /api/play/history?client=…`).

**Audio (opsional).** Letakkan berkas suara di `frontend/public/audio/<nama>.mp3` (lalu build ulang, atau salin langsung ke
`frontend/dist/audio/`). Bila berkasnya tidak ada, isyarat dilewati. Daftar isyarat yang dirancang: [AUDIO.md](AUDIO.md).

Bila kamu ingin satu server FastAPI untuk semuanya, `app/main.py` memasang mode bermain di `/api/play`
(`uvicorn app.main:app`), tetapi untuk bermain cukup gunakan `app.play.asgi:app` di atas — itu yang diuji penuh (lihat batas di ASUMSI.md §D).

## Arsitektur

Logika permainan terpisah dari tampilan, dan aturan dipisah dari strategi bot:

```
backend/app/play/
  core.py        Match, Player, satuan HP (persepuluh), pembunuhan/pengungkapan, evaluasi kemenangan (prioritas §10)
  abilities.py   definisi skill → prompt yang sah per pemain (slot malam/siang), validasi aksi, pewarisan Awakening
  night.py       urutan penyelesaian malam (§9): mimpi → perlindungan → damage → racun/obat → kematian → healing → duri →
                 pembangkitan → rekrutmen → hasil informasi; pratinjau kematian untuk Soulweaver
  day.py         voting (bobot, skip, abstain), skill voting, sidang Hakim, Impostor
  room.py        ruang & mesin fase (lobi → malam → pagi → diskusi → voting → hasil → pasca-voting → ...), chat, bot terjadwal
  bots.py        strategi bot (hanya dari prompt sah + pengetahuan kursinya)
  views.py       tampilan JSON per pemain (satu-satunya pintu keluar data ke klien)
  messages.py    teks pengumuman kematian & kejadian per penyebab (mengikuti dokumen "Pesan Kematian"); satu-satunya tempat mengganti kalimat
  store.py       riwayat pertandingan (SQLite stdlib, per id perangkat, dipangkas otomatis)
  catalog.py     data role/aturan untuk halaman Daftar Role & Aturan (dari meta_data.json + app/roles.py),
                 Patch Notes (patch_notes.json) dan Lore (lore_data.json)
  api.py         HTTP (Starlette): buat/gabung ruang, aksi, sinkronisasi long-poll, riwayat & lore; pembersihan ruang; ticker
  asgi.py        aplikasi mandiri: API + file frontend
frontend/src/    React + TypeScript; hanya merender yang dikirim server (lihat frontend/README.md)
  game/tap.ts    teks strip & efek singkat untuk aksi "tekan foto" (aturannya tetap di server)
  audio.ts       isyarat audio opsional (dilewati bila berkas tidak ada)
```

Menambah role/skill: tambahkan data role (`app/roles.py`, `meta_data.json` untuk kartu), definisikan slot di `abilities.py`,
efeknya di `night.py`/`day.py`, lalu tes di `tests/`. Frontend tidak perlu diubah untuk aksi yang memakai jenis prompt yang ada.

Sinkronisasi memakai long-poll `GET /api/play/rooms/{kode}?token=…&since=<versi>&wait=<detik>`: server menahan permintaan
sampai ada perubahan (maksimal 25 detik). Semua perubahan state menaikkan versi ruang.

## Pengujian

```bash
cd backend
python -m pytest -q          # 322 tes, ± 1 menit
```

Diuji dengan Python 3.13, Starlette 1.7.0, Uvicorn 0.54.0, pytest 9.1.1 (`pytest.ini` sudah mengatur `pythonpath`).

| Berkas | Mencakup |
|---|---|
| `test_engine.py` | 59 tes engine simulasi lama |
| `test_play_night.py` | matematika HP/damage dan urutan malam untuk seluruh role |
| `test_play_day.py`, `test_play_win.py` | voting, skill voting, Impostor, prioritas & semua jenis kemenangan |
| `test_play_room.py` | lobi, komposisi 11 pemain (300 seed), fase, chat, validasi aksi di server |
| `test_play_views.py` | siapa boleh melihat apa (role, tim, hasil investigasi, HP, chat) |
| `test_play_sim.py` | puluhan game penuh dengan invarian, uji **non-interferensi** (menukar rahasia pemain yang tidak boleh diketahui tidak boleh mengubah tampilan seorang pemain), fuzz input sembarang |
| `test_play_bots.py` | bot tidak memakai rahasia, aksi bot selalu diterima server |
| `test_play_http.py` | server uvicorn sungguhan: error JSON, CORS, long-poll, file frontend, satu game penuh → lobi → game kedua |
| `test_play_manager.py` | kode ruang, pembersihan ruang, isolasi error ticker, katalog |
| `test_play_playtest.py` | aturan hasil uji coba v0.15: kutukan Dukun, Pemulihan Massal Cassel, Legend saling kenal, Trait berpihak ke Tim Jahat, imunitas Survivor, Impostor opsional, tanda serangan, kartu peran, layar peran |
| `test_play_history.py` | riwayat SQLite: simpan/baca, hak akses per id perangkat, pemangkasan, token tidak tersimpan, hook Manager, Patch Notes & Lore |
| `conftest.py` | database riwayat selalu berkas sementara (tes tidak pernah menyentuh `backend/data`) |

## Simulation Lab v0.14.0 (engine simulasi asli)

Strategic simulator untuk aturan Werewolf 11 pemain; masih tahap fondasi, belum simulator AI strategis lengkap.
Jangan menggunakannya sebagai bukti keseimbangan role.

Milestone v0.14.0:
- Komposisi tetap 11 pemain: 6 baik, 3 jahat, 2 netral; Penerawang dan Sorcerer wajib; role tidak boleh duplikat.
- Klasifikasi netral dinamis (pengganggu, aktif, pasif) untuk kondisi menang dasar Good/Evil/Myth.
- Voting: vote (termasuk diri sendiri), skip, abstain, simpan vote Penghasut; skip menjadi pembanding hasil.
- Sidang Hakim, vote tersimpan Penghasut (damage tersimpan), helper Althea (attachment, aktivasi buff, vote tambahan host), buff Victim.
- Vampir 0.3 magic damage (0.6 dengan buff Althea), heal mengikuti damage aktual.
- Informasi tim jahat: rekan & role terungkap pagi setelah malam pertama; ramalan Sorcerer malam pertama privat.
- Private-state endpoint terpisah dari public-state.

Batas: engine ini belum mengimplementasikan seluruh 30 role (itu dikerjakan di mode bermain di atas).

```bash
cd backend
uvicorn app.main:app --reload     # dokumentasi API: http://localhost:8000/docs
```

Endpoint penting: `GET /api/health`, `GET /api/roles`, `GET /api/skills`, `POST /api/game/random`, `POST /api/game/preview`,
`GET /api/game/{seed}`, `GET /api/game/{seed}/private/{player_id}`, `POST /api/game/{seed}/votes`, serta endpoint fase
(`/judge`, `/woman-override`, `/penghasut-cancel`, `/penghasut-damage`, `/althea/attach`, `/althea/activate-buff`,
`/resolve-voting`, `/post-voting`, `/actions`, `/resolve-night`).

Catatan keamanan: private-state endpoint engine simulasi hanya memisahkan data berdasarkan player ID yang diminta; belum ada
autentikasi. Jangan expose API simulasi ini ke publik. (Mode bermain memakai token per pemain dan terpisah dari ini.)

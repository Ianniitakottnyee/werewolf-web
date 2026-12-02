# Frontend — Werewolf Mode Bermain

React 19 + TypeScript, routing berbasis hash (`#/start`, `#/room/KODE`, ...), tanpa library state, satu file CSS.
Frontend **tidak memegang aturan permainan**: semua yang tampil (role, aksi yang boleh dipilih, hasil investigasi, HP,
timer) datang dari server per pemain (`RoomView`, lihat `src/types.ts` ↔ `backend/app/play/views.py`).

## Cara build

| Perintah | Keterangan |
|---|---|
| `npm install` | pasang dependensi |
| `npm run dev` | Vite dev server di http://localhost:5173, `/api` di-proxy ke backend `localhost:8000` |
| `npm run build` | build produksi dengan Vite → `dist/` |
| `npm run typecheck` | `tsc --noEmit` |
| `npm run build:local` | build tanpa Vite memakai esbuild (hasil sama untuk server: `dist/index.html` + `dist/assets/app.{js,css}`; isi `public/` ikut disalin ke `dist/`) |

`build:local` mencari esbuild di folder `NODE_TOOLS` (bawaan `/opt/npm-tools/node_modules`). Setelah `npm install`,
esbuild sudah ada di `node_modules` (dependensi Vite), jadi:

```bash
NODE_TOOLS="$PWD/node_modules" npm run build:local
```

> Catatan jujur: bundel `dist/` yang ikut dalam proyek dibangun dengan `build:local` (lingkungan pengembangan saya
> tidak punya internet, jadi `vite.config.ts` belum pernah dijalankan di sana). Jika `npm run build` bermasalah,
> pakai `build:local`. Pemeriksaan tipe dijalankan dengan stub tipe React sederhana karena `@types/react` tidak tersedia
> offline; jalankan `npm run typecheck` di mesinmu untuk pemeriksaan penuh.

## Menyajikan hasil build

Server mandiri backend menyajikan `frontend/dist` sekaligus API-nya:

```bash
cd ../backend
uvicorn app.play.asgi:app --host 0.0.0.0 --port 8000
```

Folder lain bisa ditunjuk dengan variabel lingkungan `WEREWOLF_DIST=/path/ke/dist`.

Tautan undangan dibentuk dari alamat yang sedang dibuka host (`location.origin` + `#/join/KODE`). Host sebaiknya membuka
situs lewat alamat yang bisa dijangkau teman (IP LAN, domain, atau tunnel), bukan `localhost`.

Jika frontend dihosting terpisah dari API, set sebelum bundel dimuat:
`<script>window.WW_API_BASE = "https://api.contoh.com"</script>` (API tetap di jalur `/api/play`; backend sudah mengizinkan CORS).

## Struktur

```
src/
  main.tsx        titik masuk
  router.ts       rute hash + tautan undangan
  api.ts          klien HTTP + long-poll sinkronisasi
  useRoom.ts      hook sinkronisasi ruang (long-poll, kirim aksi, jam server)
  session.ts      token pemain & nama di localStorage (aman bila storage diblokir)
  meta.ts         katalog role/aturan dari server (/api/play/meta)
  types.ts        kontrak data (cermin views.py)
  format.ts       format tampilan (HP gaya Indonesia, nama tim)
  ui.tsx          komponen dasar (tombol, avatar, lencana faksi, modal, toast, ...)
  audio.ts        isyarat audio opsional (berkas di public/audio; dilewati diam-diam bila tidak ada)
  pages/          Home, Start (buat/gabung), Roles (+ tab Patch Notes), Rules, Lore, History (daftar + rincian pertandingan),
                  Join, Lobby (+ kartu peran), Room (pembungkus), Result (animasi menang/kalah/seri + kronologi)
  game/           layar permainan: Scene (langit malam/siang dengan peralihan halus), Game (alur tekan-foto, layar peran,
                  judul fase, animasi), PlayerCard (tanda penyerang, strip aksi, lencana pemilih, efek), TeamBar,
                  Feed (chat + log; gelembung "pop"), ChatBar (tombol ⚡), ActionSheet (panel Aksi + tab Log Aksi),
                  InfoSheet (tab Peranku, Catatan, Riwayat, Bantuan + sakelar suara)
  game/draft.ts   pilihan sementara pemain sebelum dikirim ke server
  game/tap.ts     teks strip ("BUNUH", "VOTE", ...) & efek singkat untuk aksi tekan-foto — aturannya tetap di server (`prompt.tap`)
  style.css       seluruh gaya (mobile-first, juga rapi di desktop)
public/audio/     tempat berkas suara (lihat ../AUDIO.md); isinya disalin apa adanya ke dist/audio/
```

## Alur "tekan foto"

Server menandai prompt dengan `tap: true` (peran pembunuh, Pemburu, Penghisap, Mata-mata, Impostor). Panel Aksi muncul ringkas di
kolom tengah, sehingga kedua kolom foto tetap terlihat dan bisa ditekan. Bila aksinya hanya butuh satu target tanpa opsi/centang
tambahan, satu ketukan langsung mengirim; menekan foto lain mengganti pilihan; "Batalkan" melewati aksi. Tanda penyerang
(`GameView.night_marks`) hanya dikirim server ke Tim Jahat, jadi klien cukup menggambarnya.

## Menambah role atau skill baru

Tidak ada perubahan frontend yang diperlukan untuk aksi baru: sheet aksi dibangun dari `prompts` yang dikirim server
(jenis `pick`, `confirm`, `choice`, `vote`). Teks kartu role ada di `backend/app/play/meta_data.json`.

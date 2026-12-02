# Daftar isyarat audio (rancangan)

Saat ini game **belum memuat berkas suara apa pun**. Dokumen ini hanya *daftar* isyarat yang kurancang supaya kamu bisa
merekam/mencari suaranya nanti. Hanya satu isyarat yang sudah terhubung ke game: **`malam_tiba`**. Bila berkasnya tidak ada,
isyarat dilewati diam-diam (game tetap berjalan normal).

## Cara memasang berkas

1. Simpan berkas di `frontend/public/audio/<nama>.mp3` (boleh juga `.ogg` atau `.wav`; nama = kolom "Nama berkas" di bawah).
2. Bangun ulang frontend (`npm run build` atau `npm run build:local`), **atau** langsung salin berkasnya ke `frontend/dist/audio/`.
3. Pemain bisa mematikan suara lewat tombol **?** → tab **Bantuan** → "Suara & isyarat audio".

Menghubungkan isyarat baru cukup satu baris di `frontend/src/game/Game.tsx`, misalnya di efek perubahan fase:
`if (g.phase === 'morning') void playCue('pagi_tiba');` — `playCue` (`frontend/src/audio.ts`) sendiri sudah mengecek apakah berkasnya ada.

## Saran spesifikasi rekaman

- Suara narator: satu orang, gaya **santai ala ngobrol** (bukan baku), 1–4 detik per kalimat, mono, MP3 128 kbps.
- Normalisasi sekitar −16 LUFS; efek suara lebih pendek dari 1,5 detik; musik berupa loop mulus dan lebih pelan dari narator.
- Hindari kalimat yang membocorkan peran: isyarat dipakai sama untuk semua pemain (mis. jangan ada suara khusus "Mata-mata sedang beraksi").

## A. Suara narator (kalimat santai)

| Nama berkas | Kapan diputar | Contoh kalimat | Status |
|---|---|---|---|
| `layar_peran` | Layar pembagian peran muncul | "Nih perananmu. Rahasiain baik-baik, ya!" | rancangan |
| `malam_tiba` | Awal malam pertama, tepat setelah layar peran | "Malam telah tiba… silakan pejamkan mata." | **terhubung** |
| `malam_lagi` | Awal malam ke-2 dan seterusnya | "Malam datang lagi. Tutup mata kalian, ya." | rancangan |
| `pagi_tiba` | Awal pagi | "Pagi udah datang. Silakan buka mata kalian." | rancangan |
| `ada_korban` | Pagi, ada yang gugur semalam | "Waduh… semalam ada yang nggak selamat." | rancangan |
| `malam_aman` | Pagi, tidak ada yang gugur | "Semalam aman-aman aja. Syukurlah!" | rancangan |
| `diskusi_mulai` | Awal diskusi | "Yuk mulai diskusi. Menurut kalian siapa yang mencurigakan?" | rancangan |
| `voting_mulai` | Awal voting | "Waktunya voting! Pilih siapa yang mau dikeluarkan." | rancangan |
| `waktu_hampir_habis` | 10 detik terakhir tiap fase | "Waktunya tinggal sedikit lagi, lho!" | rancangan |
| `hasil_voting` | Hasil sementara dibuka | "Hasil suaranya udah keluar…" | rancangan |
| `ada_eliminasi` | Ada pemain yang dikeluarkan lewat voting | "Satu pemain keluar dari desa." | rancangan |
| `tidak_ada_eliminasi` | Suara imbang / skip menang / voting dibatalkan | "Suaranya imbang, jadi nggak ada yang keluar hari ini." | rancangan |
| `pasca_voting` | Jendela pasca-voting (dipakai semua pemain agar tidak membocorkan Impostor) | "Menjelang malam… ada yang bergerak diam-diam." | rancangan |
| `kamu_gugur` | Pemain sendiri gugur | "Kamu gugur… tapi masih bisa ngobrol di kanal arwah, kok." | rancangan |
| `menang_tim_baik` | Tim Baik menang | "Tim Baik menang! Desa selamat!" | rancangan |
| `menang_tim_jahat` | Tim Jahat menang | "Tim Jahat menang… desa jatuh ke dalam kegelapan." | rancangan |
| `menang_netral` | Pemenang peran netral | "Ternyata bukan kedua tim — pihak netral yang tersenyum!" | rancangan |
| `seri` | Permainan seri / dihentikan | "Pertandingan berakhir seri." | rancangan |
| `kamu_menang` | Layar hasil, pemain menang | "Kamu menang! Mantap!" | rancangan |
| `kamu_kalah` | Layar hasil, pemain kalah | "Yah, kamu kalah… coba lagi yuk!" | rancangan |

## B. Efek suara

| Nama berkas | Kapan diputar | Kesan suara | Status |
|---|---|---|---|
| `ketuk_foto` | Menekan foto pemain | klik ringan | rancangan |
| `aksi_terkirim` | Aksi / suara terkirim | "tuk" konfirmasi | rancangan |
| `aksi_batal` | "Batalkan" / "Lewati" | klik turun | rancangan |
| `serang_cakar` | Efek 🗡️ di foto target (hanya pelaku) | sabetan | rancangan |
| `serang_sihir` | Efek ✨ sihir | desis energi | rancangan |
| `hisap` | Efek 🩸 Penghisap/Cassel | hisapan | rancangan |
| `tembak` | Efek 🎯 Pemburu | letusan pendek | rancangan |
| `lindungi` | Efek 🛡️ | denting perisai | rancangan |
| `sembuhkan` | Efek 💚 | bunyi chime lembut | rancangan |
| `racun` | Efek ☠️ | gelembung | rancangan |
| `ramal` | Efek 👁️ ramalan/investigasi | bisikan magis | rancangan |
| `langkah` | Efek 👣 pengintaian Mata-mata | langkah pelan | rancangan |
| `kutuk` | Efek 🔮 kutukan Dukun | gema rendah | rancangan |
| `arwah` | Efek 👻 serangan arwah / bunuh diri Ghost | desir hantu | rancangan |
| `kartu_gugur` | Animasi kartu pemain gugur | dentum + retak | rancangan |
| `kartu_balik` | Kartu berputar saat hasil sementara voting | kartu dibalik | rancangan |
| `suara_masuk` | Lencana pemilih muncul | pop kecil | rancangan |
| `judul_fase` | Judul fase kilat saat ganti fase | swoosh | rancangan |
| `tik_waktu` | Hitung mundur ≤ 10 detik | tik-tok | rancangan |
| `chat_masuk` | Gelembung chat baru | pop | rancangan |
| `aksi_siap` | Lencana ⚡ muncul (ada aksi baru) | ding | rancangan |
| `konfeti` | Animasi menang | sorak + confetti | rancangan |
| `kalah` | Animasi kalah | nada turun | rancangan |

## C. Musik latar (loop, pelan)

| Nama berkas | Kapan diputar | Suasana | Status |
|---|---|---|---|
| `musik_lobi` | Lobi | santai, ramah | rancangan |
| `musik_malam` | Fase malam | tenang tapi menegangkan | rancangan |
| `musik_siang` | Pagi & diskusi | ringan, penasaran | rancangan |
| `musik_voting` | Voting | tegang, detak naik | rancangan |
| `musik_menang` | Layar hasil menang | meriah | rancangan |
| `musik_kalah` | Layar hasil kalah / seri | sendu | rancangan |

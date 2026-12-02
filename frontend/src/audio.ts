import { session } from './session';

/**
 * Isyarat audio (opsional). Berkas diletakkan di `frontend/public/audio/<nama>.mp3` (atau .ogg/.wav) dan tersaji sebagai `/audio/<nama>.mp3`.
 * Bila berkasnya tidak ada, isyarat DILEWATI diam-diam (tanpa galat). Daftar isyarat yang dirancang ada di AUDIO.md.
 * Yang saat ini dipanggil permainan: `malam_tiba` — "malam telah tiba, silakan pejamkan mata" (awal malam pertama, setelah layar peran).
 */
const EXT = ['mp3', 'ogg', 'wav'] as const;
const found = new Map<string, Promise<string | null>>();

/** Server SPA membalas index.html (200) untuk jalur yang tidak dikenal, jadi keberadaan berkas dipastikan lewat content-type audio. */
function locate(name: string): Promise<string | null> {
  let p = found.get(name);
  if (!p) {
    p = (async () => {
      for (const ext of EXT) {
        const url = `audio/${name}.${ext}`;
        try {
          const r = await fetch(url, { method: 'HEAD' });
          if (r.ok && (r.headers.get('content-type') ?? '').toLowerCase().startsWith('audio')) return url;
        } catch { /* jaringan: anggap tidak ada */ }
      }
      return null;
    })();
    found.set(name, p);
  }
  return p;
}

let current: HTMLAudioElement | null = null;

/** Memutar satu isyarat bila suara menyala dan berkasnya ada. Mengembalikan true jika benar-benar diputar. */
export async function playCue(name: string): Promise<boolean> {
  if (!session.sound()) return false;
  const url = await locate(name);
  if (!url) return false;
  try {
    current?.pause();
    current = new Audio(url);
    await current.play();                      // bisa ditolak peramban bila belum ada interaksi pemain: abaikan
    return true;
  } catch {
    return false;
  }
}

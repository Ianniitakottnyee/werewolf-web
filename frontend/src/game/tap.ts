import type { Prompt } from '../types';

/**
 * Pilihan target dengan menekan foto pemain ("tekan foto").
 * Server menandai prompt-nya dengan `tap: true` (peran pembunuh, Pemburu, Penghisap, Mata-mata, Impostor, dst.).
 * UI hanya perlu tahu teks strip & efek singkat per skill — aturan permainan tetap di server.
 */
export const abilityOf = (p: Prompt): string => p.id.split('@')[0];
export const isTap = (p: Prompt): boolean => !!p.tap && p.kind === 'pick';
/** Satu ketukan langsung mengirim pilihan (tanpa tombol Konfirmasi): hanya bila tidak ada opsi/centang tambahan dan targetnya satu. */
export const isInstant = (p: Prompt): boolean => isTap(p) && p.max <= 1 && p.flags.length === 0 && p.options.length === 0;

/** Teks strip di bawah foto target. Tanda penyerang (lingkaran merah muda) hanya dikirim server ke Tim Jahat. */
const VERB: Record<string, string> = {
  claw: 'BUNUH', sorc_attack: 'BUNUH', greed_attack: 'BUNUH', ghost_attack: 'BUNUH', ghost_suicide: 'BUNUH', dukun_attack: 'BUNUH',
  release: 'BUNUH', legend_kill: 'BUNUH', trait_kill: 'BUNUH', impostor_kill: 'BUNUH', drain: 'ISAP', shoot: 'TEMBAK', visit: 'INTAI',
};
export const verbOf = (p: Prompt): string => VERB[abilityOf(p)] ?? 'PILIH';
const PHRASE: Record<string, string> = { BUNUH: 'membunuh', ISAP: 'mengisap', TEMBAK: 'menembak', INTAI: 'mengintai', PILIH: 'memilih' };
/** Kata kerja untuk petunjuk di panel aksi: "Ketuk foto target untuk membunuh." */
export const phraseOf = (p: Prompt): string => PHRASE[verbOf(p)] ?? 'memilih';

/** Warna strip: 'kill' merah muda (serangan), 'spy' toska (pengintaian milik Mata-mata sendiri). */
export const stripTone = (p: Prompt): 'kill' | 'spy' => (abilityOf(p) === 'visit' ? 'spy' : 'kill');

/** Efek visual singkat di foto target saat pemain menekan/mengirim pilihan (hanya terlihat oleh pemain itu sendiri). */
const FX: Record<string, string> = {
  claw: 'slash', trait_kill: 'slash', legend_kill: 'slash', greed_attack: 'slash', release: 'slash', dukun_attack: 'curse', impostor_kill: 'slash',
  sorc_attack: 'magic', ghost_attack: 'ghost', ghost_suicide: 'ghost', drain: 'bite', shoot: 'shoot', visit: 'step',
  protect: 'shield', heal: 'heal', cure_use: 'heal', poison_use: 'poison', divine: 'eye', sorc_divine: 'eye', trait_inspect: 'eye',
};
export const fxOf = (p: Prompt): string => FX[abilityOf(p)] ?? 'magic';

export const FX_ICON: Record<string, string> = {
  slash: '🗡️', magic: '✨', bite: '🩸', shoot: '🎯', shield: '🛡️', heal: '💚', poison: '☠️', eye: '👁️', step: '👣', ghost: '👻', curse: '🔮',
};

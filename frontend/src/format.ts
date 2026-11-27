import type { Faction } from './types';

/** 1.5 -> "1,5" (gaya Indonesia). */
export const hp = (n: number | null | undefined): string => (n == null ? '–' : n.toFixed(1).replace('.', ','));

export const FACTION_NAME: Record<Faction, string> = { good: 'Tim Baik', evil: 'Tim Jahat', neutral: 'Netral' };

export function pad2(n: number): string {
  return n < 10 ? `0${n}` : String(n);
}

/** Warna avatar bulat dari nomor kursi (stabil, tanpa foto). */
const HUES = [199, 24, 280, 150, 340, 48, 215, 8, 170, 262, 95];
export const seatHue = (seat: number): number => HUES[(seat - 1) % HUES.length];

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand('copy');
      ta.remove();
      return ok;
    } catch {
      return false;
    }
  }
}

import type { Prompt } from '../types';
import { isTap } from './tap';

/** Pilihan sementara pemain untuk satu prompt (belum dikirim ke server). */
export interface Draft { option: string | null; targets: number[]; flags: string[]; editing: boolean }

export const emptyDraft = (p: Prompt): Draft => ({ option: p.kind === 'vote' ? 'vote' : null, targets: [], flags: [], editing: false });

export const editDraft = (p: Prompt): Draft => ({
  option: p.chosen?.option ?? (p.kind === 'vote' ? 'vote' : null),
  targets: [...(p.chosen?.targets ?? [])],
  flags: [...(p.chosen?.flags ?? [])],
  editing: true,
});

/** Prompt tekan-foto yang sudah terkirim tetap bisa diganti (tekan foto lain) selama belum terkunci. */
export const isEditable = (p: Prompt, d: Draft | undefined): boolean =>
  p.status === 'open' || (p.status === 'submitted' && (!!d?.editing || isTap(p)));

/** Prompt yang dijawab dengan memilih pemain → panel ringkas di kolom tengah supaya kartu pemain tetap terlihat dan bisa ditekan. */
export const wantsTargets = (p: Prompt): boolean => p.kind === 'pick' || p.options.some((o) => o.needs_target);

/** Apakah prompt ini sekarang membutuhkan pemilihan target (lewat kartu pemain atau chip)? */
export function needsTargets(p: Prompt, d: Draft): boolean {
  if (p.kind === 'pick') return p.targets.length > 0;
  if (p.kind === 'choice' || p.kind === 'vote') return !!p.options.find((o) => o.value === d.option)?.needs_target;
  return false;
}

export function canSubmit(p: Prompt, d: Draft): boolean {
  if (p.kind === 'confirm') return true;
  const max = Math.max(1, p.max);
  if (p.kind === 'pick') return d.targets.length >= Math.max(1, p.min) && d.targets.length <= max;
  const o = p.options.find((x) => x.value === d.option);
  if (!o || o.disabled) return false;
  return o.needs_target ? d.targets.length >= 1 && d.targets.length <= max : true;
}

export function toggleTarget(p: Prompt, d: Draft, seat: number): Draft {
  const max = Math.max(1, p.max);
  if (d.targets.includes(seat)) return { ...d, targets: d.targets.filter((s) => s !== seat) };
  if (max === 1) return { ...d, targets: [seat] };
  const next = [...d.targets, seat];
  return { ...d, targets: next.length > max ? next.slice(next.length - max) : next };
}

export const rangeText = (p: Prompt): string => {
  const lo = Math.max(1, p.min);
  const hi = Math.max(1, p.max);
  return lo === hi ? `${lo} pemain` : `${lo}–${hi} pemain`;
};

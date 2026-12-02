import { hp } from '../format';
import type { PlayerView } from '../types';
import { Avatar } from '../ui';
import { FX_ICON } from './tap';

const EMBLEM: Record<string, string> = { Rekan: '😈', Terungkap: '👁', Host: '🔗', Target: '🎯', Legend: '⭐', Myth: '🌟', 'Saling kenal': '🤝' };

export interface CardStrip { text: string; tone: 'kill' | 'spy' | 'vote' }
export interface CardFx { kind: string; key: number }

/**
 * Kartu pemain. Urutan lapisan (seperti referensi): nomor kursi kuning, tag role di atas, foto bulat, tanda penyerang (lingkaran merah muda
 * berisi nomor kursi), strip aksi di bawah kartu ("BUNUH"), nama di dasar kartu.
 */
export function PlayerCard(props: {
  p: PlayerView; side: 'left' | 'right'; meRole?: string; selectable?: boolean; selected?: boolean; dim?: boolean;
  marks?: number[]; strip?: CardStrip | null; voters?: number[] | null; flipDelay?: number; fx?: CardFx | null; dying?: boolean; onTap?: () => void;
}) {
  const { p, side, meRole, selectable, selected, dim, marks = [], strip, voters, flipDelay = 0, fx, dying, onTap } = props;
  const roleText = p.is_me ? meRole : p.role;
  const ally = !p.is_me && p.tags.includes('Rekan');                   // rekan Tim Jahat (termasuk Mata-mata penyusup): tag biru
  const tone = p.is_me ? 'me' : ally ? 'ally' : p.role_faction ?? '';
  const emblem = p.tags.map((t) => EMBLEM[t]).find(Boolean);
  const cls = [
    'pcard', side, p.is_me ? 'me' : '', p.alive ? '' : 'dead', selectable ? 'selectable' : '', selected ? 'selected' : '', dim ? 'dim' : '',
    dying ? 'dying' : '', voters ? 'flip' : '', marks.length ? 'marked' : '', strip ? `striped ${strip.tone}` : '',
  ].filter(Boolean).join(' ');
  const label = `Pemain ${p.seat}, ${p.name}${p.is_me ? ' (kamu)' : ''}${p.alive ? '' : ', gugur'}${roleText ? `, ${roleText}` : ''}`
    + `${p.vote_count != null ? `, ${p.vote_count} suara` : ''}${marks.length ? `, ditandai untuk diserang oleh pemain ${marks.join(' dan ')}` : ''}${strip ? `, ${strip.text}` : ''}`;
  return (
    <div className={`cell ${side}`}>
      <button type="button" className={cls} onClick={onTap} aria-label={label} aria-pressed={selectable ? !!selected : undefined} disabled={!selectable && !onTap}
              style={voters ? { animationDelay: `${flipDelay}ms` } : undefined}>
        <span className="seat-badge">{p.seat}</span>
        {roleText && <span className={`role-tag ${tone}${roleText.length > 9 ? ' long' : ''}`}>{roleText}</span>}
        <span className="pc-avatar">
          <Avatar emoji={p.avatar} seat={p.seat} size={44} />
          {!p.alive && <span className="grave" aria-hidden>✝</span>}
          {emblem && <span className="emblem" aria-hidden title={p.tags.join(', ')}>{emblem}</span>}
          {selected && <span className="check" aria-hidden>✔</span>}
          {marks.length > 0 && (
            <span className={`atk-marks n${Math.min(marks.length, 5)}`} aria-hidden title={`Diserang oleh pemain ${marks.join(', ')}`}>
              {marks.map((s) => <i key={s}>{s}</i>)}
            </span>
          )}
          {fx && <span key={fx.key} className={`fx fx-${fx.kind}`} aria-hidden>{FX_ICON[fx.kind] ?? '✨'}</span>}
        </span>
        {p.is_me && p.hp != null && p.alive && <span className="hp-pill" title="HP-mu">♥ {hp(p.hp)}</span>}
        {p.vote_count != null && p.vote_count > 0 && <span className="vote-badge" title="Suara masuk">{p.vote_count}</span>}
        {voters && voters.length > 0 && (
          <span className="voters" aria-hidden title={`Dipilih oleh pemain ${voters.join(', ')}`}>
            {voters.slice(0, 5).map((s) => <i key={s}>{s}</i>)}
            {voters.length > 5 && <i className="more">+{voters.length - 5}</i>}
          </span>
        )}
        <span className={`pc-name${p.exposed ? ' exposed' : ''}`} title={p.exposed ? 'Identitas terungkap' : undefined}>{p.name}</span>
        {strip && <span className={`strip ${strip.tone}`} aria-hidden>{strip.text}</span>}
      </button>
    </div>
  );
}

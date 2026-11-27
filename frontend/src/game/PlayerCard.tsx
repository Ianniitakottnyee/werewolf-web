import { hp } from '../format';
import type { PlayerView } from '../types';
import { Avatar } from '../ui';

const EMBLEM: Record<string, string> = { Rekan: '😈', Terungkap: '👁', Host: '🔗', Target: '🎯', Legend: '⭐', Myth: '🌟' };

export function PlayerCard(props: {
  p: PlayerView; side: 'left' | 'right'; meRole?: string; myHp?: number; selectable?: boolean; selected?: boolean; dim?: boolean; onTap?: () => void;
}) {
  const { p, side, meRole, selectable, selected, dim, onTap } = props;
  const roleText = p.is_me ? meRole : p.role;
  const tone = p.is_me ? 'me' : p.role_faction ?? '';
  const emblem = p.tags.map((t) => EMBLEM[t]).find(Boolean);
  const cls = ['pcard', side, p.is_me ? 'me' : '', p.alive ? '' : 'dead', selectable ? 'selectable' : '', selected ? 'selected' : '', dim ? 'dim' : ''].join(' ');
  const label = `Pemain ${p.seat}, ${p.name}${p.is_me ? ' (kamu)' : ''}${p.alive ? '' : ', gugur'}${roleText ? `, ${roleText}` : ''}${p.vote_count != null ? `, ${p.vote_count} suara` : ''}`;
  return (
    <button type="button" className={cls} onClick={onTap} aria-label={label} aria-pressed={selectable ? !!selected : undefined} disabled={!selectable && !onTap}>
      <span className="seat-badge">{p.seat}</span>
      {roleText && <span className={`role-tag ${tone}${roleText.length > 9 ? ' long' : ''}`}>{roleText}</span>}
      <span className="pc-avatar">
        <Avatar emoji={p.avatar} seat={p.seat} size={44} />
        {!p.alive && <span className="grave" aria-hidden>✝</span>}
        {emblem && <span className="emblem" aria-hidden title={p.tags.join(', ')}>{emblem}</span>}
        {selected && <span className="check" aria-hidden>✔</span>}
      </span>
      {p.is_me && p.hp != null && p.alive && <span className="hp-pill" title="HP-mu">♥ {hp(p.hp)}</span>}
      {p.vote_count != null && p.vote_count > 0 && <span className="vote-badge" title="Suara masuk">{p.vote_count}</span>}
      <span className="pc-name">{p.name}</span>
    </button>
  );
}

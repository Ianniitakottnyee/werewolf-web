import type { Faction, PlayerView } from '../types';

const Blocks = ({ total, lit, kind }: { total: number; lit: number; kind: 'good' | 'evil' }) => (
  <span className={`tb-blocks ${kind}`} aria-hidden>
    {Array.from({ length: total }, (_, i) => (
      <i key={i} className={i < lit ? 'lit' : ''} data-gap={kind === 'good' && i === 2 ? '1' : undefined} />
    ))}
  </span>
);

/** Bar "TIM BAIK vs jahat" ala screenshot. Komposisi tetap 6/3/2; blok redup = pemain gugur yang rolenya sudah terungkap. */
export function TeamBar({ players, mine, bar }: { players: PlayerView[]; mine: Faction; bar: { good: number; evil: number; neutral: number } }) {
  const dead = (f: Faction) => players.filter((p) => !p.alive && p.role_faction === f).length;
  const good = Math.max(0, bar.good - dead('good'));
  const evil = Math.max(0, bar.evil - dead('evil'));
  const neutral = Math.max(0, bar.neutral - dead('neutral'));
  const label = { good: 'TIM BAIK', evil: 'TIM JAHAT', neutral: 'NETRAL' }[mine];
  return (
    <div className="teambar" role="img" aria-label={`Tim Baik ${good} dari ${bar.good}, Tim Jahat ${evil} dari ${bar.evil}, Netral ${neutral} dari ${bar.neutral}. Kamu ${label}.`}>
      <div className="tb-row">
        <span className="tb-face">😇</span>
        <Blocks total={bar.good} lit={good} kind="good" />
        <span className="tb-vs">VS</span>
        <Blocks total={bar.evil} lit={evil} kind="evil" />
        <span className="tb-face">😈</span>
      </div>
      <div className="tb-foot">
        <span className={`tb-me ${mine}`}>{label}</span>
        <span className="tb-neutral">⚪ Netral {neutral}</span>
      </div>
    </div>
  );
}

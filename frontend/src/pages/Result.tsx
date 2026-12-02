import { useMemo, useState } from 'react';
import { hp } from '../format';
import type { ChronicleEntry, LogEntry, ResultPlayer, ResultView } from '../types';
import { Avatar, Btn, Confirm, FactionBadge } from '../ui';
import { navigate } from '../router';

export const MOOD = {
  win: { emoji: '🏆', title: 'KAMU MENANG!' },
  lose: { emoji: '💀', title: 'KAMU KALAH' },
  draw: { emoji: '⚖️', title: 'PERMAINAN SERI' },
} as const;

/* ───────────── animasi menang / kalah / seri (murni CSS; dimatikan oleh prefers-reduced-motion) ───────────── */
const CONFETTI = ['#ffc83d', '#4be07f', '#3db5ff', '#ff5b8c', '#a58bff', '#ffffff'];

export function Celebration({ mood }: { mood: 'win' | 'lose' | 'draw' }) {
  const bits = useMemo(() => {
    const n = mood === 'win' ? 34 : mood === 'lose' ? 18 : 12;
    return Array.from({ length: n }, (_, i) => {
      const k = (i * 37 + 11) % 97;                       // deret semu-acak yang stabil
      return {
        left: (k * 13) % 100,
        delay: ((k * 7) % 25) / 10,
        dur: 2.6 + ((k * 3) % 18) / 10,
        size: 6 + (k % 7),
        rot: (k * 29) % 360,
        color: CONFETTI[i % CONFETTI.length],
      };
    });
  }, [mood]);
  return (
    <div className={`celebrate ${mood}`} aria-hidden>
      {bits.map((b, i) => (
        <i key={i} style={{ left: `${b.left}%`, animationDelay: `${b.delay}s`, animationDuration: `${b.dur}s`, width: b.size, height: mood === 'lose' ? b.size * 2.6 : b.size * 1.6, background: mood === 'win' ? b.color : undefined, ['--rot' as string]: `${b.rot}deg` }} />
      ))}
    </div>
  );
}

/* ───────────── kronologi lengkap ───────────── */
const KIND_ICON: Record<string, string> = { act: '🎯', hit: '💥', heal: '💚', death: '💀', vote: '🗳️', info: '🔎', sys: '📣', revive: '✨' };

function stagesOf<T extends { stage: string }>(rows: T[]): string[] {
  return [...new Set(rows.map((r) => r.stage))];
}

export function Chronicle({ entries, players }: { entries: ChronicleEntry[]; players: ResultPlayer[] }) {
  const [seat, setSeat] = useState(0);
  const rows = seat ? entries.filter((e) => e.seats.includes(seat)) : entries;
  return (
    <div className="chron">
      <label className="field">
        <span>Tampilkan kejadian untuk</span>
        <select value={seat} onChange={(e) => setSeat(Number(e.target.value))} aria-label="Filter pemain">
          <option value={0}>Semua pemain</option>
          {players.map((p) => <option key={p.seat} value={p.seat}>{p.seat}. {p.name} — {p.role}</option>)}
        </select>
      </label>
      {rows.length === 0 && <p className="muted">Tidak ada kejadian yang cocok.</p>}
      {stagesOf(rows).map((st) => (
        <section key={st} className="chron-stage">
          <h4>{st}</h4>
          <ul>
            {rows.filter((e) => e.stage === st).map((e) => (
              <li key={e.id} className={`ck-${e.kind}`}>
                <span className="ck-ic" aria-hidden>{KIND_ICON[e.kind] ?? '•'}</span>
                <span>{e.text}</span>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

function PublicLog({ log }: { log: LogEntry[] }) {
  const days = [...new Set(log.map((e) => e.day))];
  return (
    <div className="logview">
      {days.map((d) => (
        <section key={d}>
          <h4>Hari ke-{d}</h4>
          <ul>{log.filter((e) => e.day === d).map((e) => <li key={e.id} className={e.kind}>{e.text}</li>)}</ul>
        </section>
      ))}
    </div>
  );
}

/** Isi layar hasil (dipakai layar akhir permainan dan rincian riwayat). */
export function ResultBody({ result, mySeat }: { result: ResultView; mySeat?: number | null }) {
  const [showLog, setShowLog] = useState(false);
  const [tab, setTab] = useState<'chron' | 'public'>('chron');
  const mood = MOOD[result.my_result];
  const winners = new Set(result.winning_seats);
  const hasChron = (result.chronicle?.length ?? 0) > 0;
  return (
    <>
      <header className={`res-banner ${result.my_result}`}>
        <Celebration mood={result.my_result} />
        <div className="res-emoji" aria-hidden>{mood.emoji}</div>
        <h1>{mood.title}</h1>
        <h2>{result.headline}</h2>
        <p>{result.reason}</p>
        <small>Berlangsung {result.days} hari</small>
      </header>

      <section className="card">
        <h2 className="h2">Peran semua pemain</h2>
        <ul className="res-players">
          {result.players.map((p) => (
            <li key={p.seat} className={`${winners.has(p.seat) ? 'won' : ''}${p.alive ? '' : ' dead'}${p.seat === mySeat ? ' mine' : ''}`}>
              <span className="seat-no">{p.seat}</span>
              <Avatar emoji={p.avatar} seat={p.seat} size={38} />
              <div className="rp-main">
                <b>{p.name}{p.seat === mySeat && <em className="you"> (kamu)</em>}</b>
                <span className="rp-role">
                  {p.orig_role !== p.role ? <>{p.orig_role} <em>→</em> {p.role}</> : p.role}
                </span>
              </div>
              <div className="rp-side">
                <FactionBadge faction={p.faction} />
                <small>{p.alive ? `Hidup · ♥ ${hp(p.hp)}` : 'Gugur'}</small>
              </div>
              {winners.has(p.seat) && <span className="trophy" title="Pemenang" aria-label="Pemenang">🏆</span>}
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <button className="linkish big" onClick={() => setShowLog(!showLog)} aria-expanded={showLog}>
          {showLog ? 'Sembunyikan kronologi ▲' : 'Lihat kronologi permainan ▼'}
        </button>
        {showLog && (
          <>
            {hasChron && (
              <div className="tabs small" role="tablist">
                <button role="tab" aria-selected={tab === 'chron'} className={tab === 'chron' ? 'on' : ''} onClick={() => setTab('chron')}>Detail aksi</button>
                <button role="tab" aria-selected={tab === 'public'} className={tab === 'public' ? 'on' : ''} onClick={() => setTab('public')}>Log publik</button>
              </div>
            )}
            {hasChron && tab === 'chron' ? <Chronicle entries={result.chronicle} players={result.players} /> : <PublicLog log={result.timeline} />}
          </>
        )}
      </section>
    </>
  );
}

export function Result({ result, mySeat, onBack, onLeave, busy }: { result: ResultView; mySeat: number | null; onBack: () => void; onLeave: () => void; busy: boolean }) {
  const [leaving, setLeaving] = useState(false);
  return (
    <div className="page-bg result-bg">
      <div className="page wide result">
        <ResultBody result={result} mySeat={mySeat} />
        <div className="res-actions">
          <Btn kind="primary" block busy={busy} onClick={onBack}>↩ Kembali ke Lobi</Btn>
          <Btn kind="ghost" block onClick={() => navigate('/history')}>🕘 Lihat Riwayat Pertandingan</Btn>
          <Btn kind="ghost" block onClick={() => setLeaving(true)}>Keluar</Btn>
        </div>
      </div>
      {leaving && <Confirm title="Keluar dari ruang?" text="Kamu akan meninggalkan ruang ini." ok="Keluar" danger onOk={onLeave} onCancel={() => setLeaving(false)} />}
    </div>
  );
}

import { useState } from 'react';
import { hp } from '../format';
import type { LogEntry, ResultView } from '../types';
import { Avatar, Btn, Confirm, FactionBadge } from '../ui';

const MOOD = {
  win: { emoji: '🏆', title: 'KAMU MENANG!' },
  lose: { emoji: '💀', title: 'KAMU KALAH' },
  draw: { emoji: '⚖️', title: 'PERMAINAN SERI' },
} as const;

function Timeline({ log }: { log: LogEntry[] }) {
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

export function Result({ result, onBack, onLeave, busy }: { result: ResultView; onBack: () => void; onLeave: () => void; busy: boolean }) {
  const [showLog, setShowLog] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const mood = MOOD[result.my_result];
  const winners = new Set(result.winning_seats);
  return (
    <div className="page-bg result-bg">
      <div className="page wide result">
        <header className={`res-banner ${result.my_result}`}>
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
              <li key={p.seat} className={`${winners.has(p.seat) ? 'won' : ''}${p.alive ? '' : ' dead'}`}>
                <span className="seat-no">{p.seat}</span>
                <Avatar emoji={p.avatar} seat={p.seat} size={38} />
                <div className="rp-main">
                  <b>{p.name}</b>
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
          {showLog && <Timeline log={result.timeline} />}
        </section>

        <div className="res-actions">
          <Btn kind="primary" block busy={busy} onClick={onBack}>↩ Kembali ke Lobi</Btn>
          <Btn kind="ghost" block onClick={() => setLeaving(true)}>Keluar</Btn>
        </div>
      </div>
      {leaving && <Confirm title="Keluar dari ruang?" text="Kamu akan meninggalkan ruang ini." ok="Keluar" danger onOk={onLeave} onCancel={() => setLeaving(false)} />}
    </div>
  );
}

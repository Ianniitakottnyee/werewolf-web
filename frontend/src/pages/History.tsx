import { useEffect, useState } from 'react';
import { api } from '../api';
import { navigate } from '../router';
import { session } from '../session';
import type { HistoryDetail, HistoryRow } from '../types';
import { Btn, Page, Spinner } from '../ui';
import { ResultBody } from './Result';

const RESULT_LABEL = { win: 'Menang', lose: 'Kalah', draw: 'Seri' } as const;
const RESULT_ICON = { win: '🏆', lose: '💀', draw: '⚖️' } as const;

/** Epoch detik → "sen, 30 Nov 2026 21.09" (zona waktu perangkat). */
export function fmtWhen(sec: number): string {
  try {
    return new Date(sec * 1000).toLocaleString('id-ID', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  } catch {
    return new Date(sec * 1000).toISOString();
  }
}

/** Menu Riwayat Pertandingan: daftar permainan yang pernah kamu ikuti di perangkat ini (tanpa akun). */
export function History() {
  const [rows, setRows] = useState<HistoryRow[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [n, setN] = useState(0);

  useEffect(() => {
    let live = true;
    setErr(null);
    api.history(session.clientId(), 100)
      .then((r) => live && setRows(r.matches))
      .catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [n]);

  if (err) return <Page title="Riwayat"><div className="card center"><p>{err}</p><Btn onClick={() => setN(n + 1)}>Coba lagi</Btn></div></Page>;
  if (!rows) return <Page title="Riwayat"><Spinner /></Page>;

  const win = rows.filter((r) => r.my_result === 'win').length;
  const lose = rows.filter((r) => r.my_result === 'lose').length;
  const draw = rows.length - win - lose;

  return (
    <Page title="Riwayat Pertandingan">
      {rows.length === 0 ? (
        <div className="card center">
          <p className="hist-empty-ic" aria-hidden>🕘</p>
          <p><b>Belum ada pertandingan tersimpan.</b></p>
          <p className="muted">Setelah satu permainan selesai, hasil lengkapnya (peran semua pemain + kronologi) otomatis tersimpan di sini.</p>
          <Btn kind="primary" onClick={() => navigate('/start')}>▶ Mulai bermain</Btn>
        </div>
      ) : (
        <>
          <section className="card hist-sum">
            <div><b>{rows.length}</b><small>Main</small></div>
            <div className="w"><b>{win}</b><small>Menang</small></div>
            <div className="l"><b>{lose}</b><small>Kalah</small></div>
            <div className="d"><b>{draw}</b><small>Seri</small></div>
          </section>
          <ul className="hist-list">
            {rows.map((r) => (
              <li key={r.id}>
                <button className={`hist-row ${r.my_result}`} onClick={() => navigate(`/history/${r.id}`)}>
                  <span className="hist-ic" aria-hidden>{RESULT_ICON[r.my_result]}</span>
                  <span className="hist-main">
                    <b>{RESULT_LABEL[r.my_result]} — {r.headline}</b>
                    <span>Sebagai <em>{r.my_role}</em> (kursi {r.my_seat}) · {r.days} hari</span>
                    <small>{fmtWhen(r.finished_at)} · Ruang {r.code} · Game #{r.game_no}</small>
                  </span>
                  <span className="hist-go" aria-hidden>›</span>
                </button>
              </li>
            ))}
          </ul>
          <p className="muted small-t center">Riwayat tersimpan per perangkat/peramban (id acak, tanpa akun) dan hanya bisa dibuka oleh perangkat yang ikut bermain.</p>
        </>
      )}
    </Page>
  );
}

/** Rincian satu pertandingan: banner hasil, peran semua pemain, kronologi detail. */
export function MatchDetail({ id }: { id: number }) {
  const [data, setData] = useState<HistoryDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    api.historyDetail(id, session.clientId())
      .then((d) => live && setData(d))
      .catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [id]);

  if (err) return <Page title="Rincian Pertandingan" back="/history"><div className="card center"><p>{err}</p><Btn onClick={() => navigate('/history')}>Kembali ke riwayat</Btn></div></Page>;
  if (!data) return <Page title="Rincian Pertandingan" back="/history"><Spinner /></Page>;

  return (
    <div className="page-bg result-bg">
      <div className="page wide result">
        <header className="page-head">
          <button className="icon-btn back" onClick={() => navigate('/history')} aria-label="Kembali">←</button>
          <h1>Rincian Pertandingan</h1>
        </header>
        <p className="muted">{fmtWhen(data.finished_at)} · Game #{data.game_no}</p>
        <ResultBody result={data} mySeat={data.my_seat} />
        <div className="res-actions">
          <Btn kind="ghost" block onClick={() => navigate('/history')}>← Kembali ke riwayat</Btn>
        </div>
      </div>
    </div>
  );
}

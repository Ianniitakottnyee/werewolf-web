import { useState } from 'react';
import { copyText } from '../format';
import { navigate, inviteLink } from '../router';
import { useMeta } from '../meta';
import { session } from '../session';
import type { RoomView, TimerPreset } from '../types';
import { Avatar, Btn, Confirm, Page, toast } from '../ui';
import type { ActInput } from '../useRoom';

export function Lobby({ view, act, code }: { view: RoomView; act: (b: ActInput) => Promise<RoomView>; code: string }) {
  const { meta } = useMeta();
  const [busy, setBusy] = useState<string | null>(null);
  const [leaving, setLeaving] = useState(false);
  const isHost = view.me.is_host;
  const link = inviteLink(code);
  const filled = view.slots.filter((s) => s.kind !== 'empty').length;
  const empties = 11 - filled;
  const bots = view.slots.filter((s) => s.kind === 'bot').length;
  const presets: TimerPreset[] = meta?.timer_presets ?? [];

  const run = async (key: string, body: ActInput) => {
    setBusy(key);
    try {
      await act(body);
    } catch (e) {
      toast((e as Error).message, 'error');
    } finally {
      setBusy(null);
    }
  };
  const copy = async () => toast((await copyText(link)) ? 'Tautan undangan disalin.' : 'Gagal menyalin. Salin manual dari kolom tautan.', 'ok');
  const share = async () => {
    if (navigator.share) {
      try { await navigator.share({ title: 'Werewolf', text: `Ayo main Werewolf bareng! Kode ruang: ${code}`, url: link }); return; } catch { /* dibatalkan */ }
    }
    void copy();
  };
  const leave = async () => {
    try { await act({ type: 'leave' }); } catch { /* sudah keluar */ }
    session.forget(code);
    navigate('/');
  };

  return (
    <Page title="Lobi" back={null} wide>
      <div className="lobby">
        <div className="lobby-main">
          <section className="card invite">
            <p className="eyebrow">Kode ruang</p>
            <div className="room-code" aria-label={`Kode ruang ${code.split('').join(' ')}`}>{code}</div>
            <label className="field">
              <span>Tautan undangan</span>
              <div className="row gap">
                <input readOnly value={link} onFocus={(e) => e.currentTarget.select()} aria-label="Tautan undangan" />
              </div>
            </label>
            <div className="row gap wrap">
              <Btn kind="primary" onClick={copy}>📋 Salin tautan</Btn>
              <Btn kind="ghost" onClick={share}>📤 Bagikan</Btn>
            </div>
            <p className="muted small-t">Teman yang membuka tautan ini langsung bergabung ke slot kosong (atau menggantikan bot).</p>
          </section>

          <section className="card">
            <h2 className="h2">Pengaturan</h2>
            <div className="field">
              <span>Kecepatan permainan</span>
              <div className="seg" role="radiogroup" aria-label="Kecepatan permainan">
                {presets.map((p) => (
                  <button key={p.key} role="radio" aria-checked={view.settings.timer_preset === p.key} disabled={!isHost}
                          className={view.settings.timer_preset === p.key ? 'on' : ''}
                          onClick={() => run('preset', { type: 'settings', timer_preset: p.key })}>
                    <b>{p.label}</b><small>{p.night}/{p.discussion}/{p.voting} dtk</small>
                  </button>
                ))}
              </div>
              <small className="muted">Waktu malam / diskusi / voting.{!isHost && ' Hanya host yang bisa mengubah.'}</small>
            </div>
            {isHost && (
              <div className="row gap wrap">
                {empties > 0 && <Btn kind="gold" busy={busy === 'bots'} onClick={() => run('bots', { type: 'bots_fill' })}>🤖 Isi {empties} slot kosong dengan bot</Btn>}
                {bots > 0 && <Btn kind="ghost" busy={busy === 'clear'} onClick={() => run('clear', { type: 'bots_clear' })}>Kosongkan bot ({bots})</Btn>}
              </div>
            )}
          </section>
        </div>

        <section className="card slots-card">
          <div className="row between">
            <h2 className="h2">Pemain ({filled}/11)</h2>
            <span className="muted small-t">{view.slots.filter((s) => s.kind === 'human').length} manusia · {bots} bot</span>
          </div>
          <ul className="slots">
            {view.slots.map((s) => {
              const me = s.seat === view.me.seat;
              return (
                <li key={s.seat} className={`slot ${s.kind}${me ? ' me' : ''}`}>
                  <span className="seat-no">{s.seat}</span>
                  {s.kind === 'empty' ? (
                    <><span className="slot-empty">Menunggu pemain…</span></>
                  ) : (
                    <>
                      <Avatar emoji={s.avatar} seat={s.seat} size={36} />
                      <span className="slot-name">{s.name}{me && <em> (kamu)</em>}</span>
                      <span className="slot-tags">
                        {s.is_host && <span className="tag gold" title="Host">👑 Host</span>}
                        {s.kind === 'bot' && <span className="tag">🤖 Bot</span>}
                        {s.kind === 'human' && <span className={`dot ${s.connected ? 'on' : 'off'}`} title={s.connected ? 'Online' : 'Terputus'} />}
                      </span>
                      {isHost && !me && (
                        <button className="icon-btn danger" aria-label={`Keluarkan ${s.name}`} title="Keluarkan" onClick={() => run(`kick${s.seat}`, { type: 'kick', seat: s.seat })}>✕</button>
                      )}
                    </>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      </div>

      <section className="card start-card">
        {isHost ? (
          <>
            {view.start_blockers.length > 0 && (
              <ul className="blockers">{view.start_blockers.map((b) => <li key={b}>{b}</li>)}</ul>
            )}
            <Btn kind="green" block disabled={!view.can_start} busy={busy === 'start'} onClick={() => run('start', { type: 'start' })}>▶ Mulai Permainan</Btn>
          </>
        ) : (
          <p className="center muted">Menunggu host memulai permainan…</p>
        )}
        <Btn kind="ghost" block onClick={() => setLeaving(true)}>Keluar dari ruang</Btn>
      </section>
      {leaving && <Confirm title="Keluar dari ruang?" text="Slotmu akan dikosongkan." ok="Keluar" danger onOk={leave} onCancel={() => setLeaving(false)} />}
    </Page>
  );
}

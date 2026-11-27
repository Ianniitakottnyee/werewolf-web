import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { session } from '../session';
import { navigate } from '../router';
import type { RoomView } from '../types';
import { Confirm, toast } from '../ui';
import { type ActInput, useCountdown } from '../useRoom';
import { ActionSheet } from './ActionSheet';
import { ChatBar } from './ChatBar';
import { type Draft, emptyDraft, isEditable, needsTargets, toggleTarget } from './draft';
import { Feed } from './Feed';
import { InfoSheet } from './InfoSheet';
import { PlayerCard } from './PlayerCard';
import { Scene, themeOf } from './Scene';
import { TeamBar } from './TeamBar';

const ExitIcon = () => (
  <svg viewBox="0 0 32 32" width="26" height="26" aria-hidden>
    <path d="M13 5h11a2 2 0 0 1 2 2v18a2 2 0 0 1-2 2H13z" fill="#5fb1ff" stroke="#0b2a6b" strokeWidth="1.6" />
    <path d="M4 16h13m-5-5 5 5-5 5" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export function Game({ view, act, now, code, offline, maxChat }: {
  view: RoomView; act: (b: ActInput) => Promise<RoomView>; now: () => number; code: string; offline: boolean; maxChat: number;
}) {
  const g = view.game!;
  const me = g.me!;
  const left = useCountdown(g.phase_ends_at, now);
  const theme = themeOf(g.phase);
  const [sheet, setSheet] = useState<'action' | 'info' | null>(null);
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [activeId, setActiveId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [leaving, setLeaving] = useState(false);

  const open = useMemo(() => g.prompts.filter((p) => p.status === 'open'), [g.prompts]);
  const setDraft = useCallback((id: string, d: Draft | null) => {
    setDrafts((prev) => {
      const next = { ...prev };
      if (d) next[id] = d; else delete next[id];
      return next;
    });
  }, []);

  /* Draft dibuang saat ganti fase/hari (pilihan lama tidak relevan lagi). */
  const phaseKey = `${g.day}:${g.phase}`;
  useEffect(() => setDrafts({}), [phaseKey]);

  /* Panel aksi terbuka otomatis setiap ada prompt baru yang menunggu; pemain bebas menutupnya. */
  const autoKey = `${phaseKey}|${open.map((p) => p.id).join(',')}`;
  const seen = useRef('');
  useEffect(() => {
    if (open.length && seen.current !== autoKey) {
      seen.current = autoKey;
      setSheet((s) => (s === 'info' ? s : 'action'));
      setActiveId(open[0].id);
    }
  }, [autoKey, open]);

  /* Semua sudah terkirim → tutup panel setelah sejenak (kecuali pemain sedang mengubah pilihan). */
  const editing = Object.values(drafts).some((d) => d.editing);
  useEffect(() => {
    if (sheet !== 'action' || open.length > 0 || editing) return;
    const t = setTimeout(() => setSheet((s) => (s === 'action' ? null : s)), 1400);
    return () => clearTimeout(t);
  }, [sheet, open.length, editing]);

  const activePrompt = sheet === 'action' ? (g.prompts.find((p) => p.id === activeId) ?? g.prompts[0]) : undefined;
  const activeDraft = activePrompt ? (drafts[activePrompt.id] ?? emptyDraft(activePrompt)) : undefined;
  const armed = !!(activePrompt && activeDraft && isEditable(activePrompt, drafts[activePrompt.id]) && needsTargets(activePrompt, activeDraft));

  const tapPlayer = (seat: number) => {
    if (!armed || !activePrompt || !activeDraft || !activePrompt.targets.includes(seat)) return;
    setDraft(activePrompt.id, toggleTarget(activePrompt, activeDraft, seat));
  };

  const submit = async (p: (typeof g.prompts)[number], d: Draft, skip: boolean) => {
    setBusy(true);
    try {
      await act({ type: 'submit', prompt_id: p.id, option: skip ? null : d.option, targets: skip ? [] : d.targets, flags: skip ? [] : d.flags, skip });
      setDraft(p.id, null);
    } catch (e) {
      toast((e as Error).message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const send = async (text: string, channel: 'all' | 'evil' | 'dead') => {
    try {
      await act({ type: 'chat', text, channel });
    } catch (e) {
      toast((e as Error).message, 'error');
      throw e;
    }
  };

  const leave = async () => {
    try { await act({ type: 'leave' }); } catch { /* abaikan */ }
    session.forget(code);
    navigate('/');
  };

  const cards = (from: number, to: number, side: 'left' | 'right') =>
    g.players.filter((p) => p.seat >= from && p.seat <= to).map((p) => (
      <PlayerCard key={p.seat} p={p} side={side} meRole={me.role_short}
                  selectable={armed && !!activePrompt?.targets.includes(p.seat)}
                  selected={armed && !!activeDraft?.targets.includes(p.seat)}
                  dim={armed && !activePrompt?.targets.includes(p.seat)}
                  onTap={() => tapPlayer(p.seat)} />
    ));

  const v = g.voting;
  const chatClosed =
    g.phase === 'night' ? 'Obrolan ditutup (malam)' : 'Obrolan ditutup';
  const low = left != null && left <= 10;

  return (
    <div className={`game theme-${theme}`}>
      <div className="scene"><Scene theme={theme} /></div>
      <button className="top-btn left" onClick={() => setLeaving(true)} aria-label="Keluar dari permainan"><ExitIcon /></button>
      <button className="top-btn right" onClick={() => setSheet('info')} aria-label="Info peran, catatan, dan bantuan">?</button>

      <main className="board">
        <aside className="col left" aria-label="Pemain 1 sampai 6">{cards(1, 6, 'left')}</aside>
        <section className="center">
          <div className="day-tab">HARI KE {g.day}</div>
          <div className="banner" role="timer" aria-label={`${g.phase_label}${left != null ? `, sisa ${left} detik` : ''}`}>
            <span className="banner-text">{g.phase_label}</span>
            {left != null && <span className={`timer${low ? ' low' : ''}`}>{left}</span>}
          </div>
          <TeamBar players={g.players} mine={me.faction} bar={g.team_bar} />
          <div className="status-panel" aria-live="polite">
            <p>{g.status_text}</p>
            {v && v.stage === 'voting' && <small>Suara masuk: {v.submitted_count}/{v.alive_count}</small>}
            {v && v.stage !== 'voting' && v.skips != null && <small>Skip: {v.skips} · Tidak memilih: {v.abstains ?? 0}</small>}
          </div>
          <Feed chat={g.chat} log={g.log} meSeat={me.seat} />
        </section>
        <aside className="col right" aria-label="Pemain 7 sampai 11">{cards(7, 11, 'right')}</aside>
      </main>

      {sheet === 'action' && g.prompts.length > 0 && (
        <ActionSheet prompts={g.prompts} players={g.players} drafts={drafts} setDraft={setDraft} activeId={activePrompt?.id ?? null}
                     setActiveId={setActiveId} busy={busy} onClose={() => setSheet(null)} onSubmit={submit} />
      )}
      <ChatBar channels={g.chat_channels} max={maxChat} closedText={chatClosed}
               actionBadge={open.length} actionActive={open.length > 0 && sheet !== 'action'}
               onAction={() => setSheet(g.prompts.length ? (sheet === 'action' ? null : 'action') : 'info')} onSend={send} />

      {sheet === 'info' && <InfoSheet game={g} onClose={() => setSheet(null)} />}
      {leaving && (
        <Confirm title="Keluar dari permainan?" ok="Keluar" danger onOk={leave} onCancel={() => setLeaving(false)}
                 text="Pemain bot akan menggantikan posisimu dan kamu tidak bisa kembali ke permainan ini." />
      )}
      {offline && <div className="offline-bar" role="alert">Koneksi terputus. Mencoba tersambung lagi…</div>}
    </div>
  );
}

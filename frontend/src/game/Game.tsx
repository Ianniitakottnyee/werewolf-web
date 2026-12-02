import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { playCue } from '../audio';
import { navigate } from '../router';
import { session } from '../session';
import type { GameView, Phase, PlayerView, Prompt, RoomView } from '../types';
import { Btn, Confirm, FactionBadge, toast } from '../ui';
import { type ActInput, useCountdown } from '../useRoom';
import { ActionSheet, type DockTab } from './ActionSheet';
import { ChatBar } from './ChatBar';
import { type Draft, editDraft, emptyDraft, isEditable, needsTargets, toggleTarget } from './draft';
import { Feed } from './Feed';
import { InfoSheet } from './InfoSheet';
import { type CardFx, type CardStrip, PlayerCard } from './PlayerCard';
import { SceneStack, themeOf } from './Scene';
import { fxOf, isInstant, isTap, stripTone, verbOf } from './tap';
import { TeamBar } from './TeamBar';

const ExitIcon = () => (
  <svg viewBox="0 0 32 32" width="26" height="26" aria-hidden>
    <path d="M13 5h11a2 2 0 0 1 2 2v18a2 2 0 0 1-2 2H13z" fill="#5fb1ff" stroke="#0b2a6b" strokeWidth="1.6" />
    <path d="M4 16h13m-5-5 5 5-5 5" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

const PHASE_ICON: Record<Phase, string> = {
  intro: '🎭', night: '🌙', morning: '🌅', discussion: '💬', voting: '🗳️', vote_review: '📊', vote_result: '⚖️', post_vote: '🌆', finished: '🏁',
};

/** Pemain yang baru saja gugur (hidup → mati di antara dua tampilan) — dipakai untuk animasi singkat di kartunya. */
function useJustDied(players: PlayerView[]): Set<number> {
  const prev = useRef<Map<number, boolean> | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const [dying, setDying] = useState<Set<number>>(() => new Set());
  useEffect(() => () => window.clearTimeout(timer.current), []);
  useEffect(() => {
    const before = prev.current;
    prev.current = new Map(players.map((p) => [p.seat, p.alive]));
    if (!before) return;
    const fresh = players.filter((p) => !p.alive && before.get(p.seat) === true).map((p) => p.seat);
    if (fresh.length === 0) return;
    setDying(new Set(fresh));
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setDying(new Set()), 2400);
  }, [players]);
  return dying;
}

/** Layar pembagian peran sebelum malam pertama: peran, faksi, dan siapa yang sudah kamu kenal. */
function IntroOverlay({ g, left, onClose }: { g: GameView; left: number | null; onClose: () => void }) {
  const me = g.me!;
  const nameOf = (s: number) => g.players.find((p) => p.seat === s)?.name ?? '';
  return (
    <div className="intro" role="dialog" aria-modal="true" aria-label="Perananmu">
      <div className="intro-card">
        <small className="intro-kicker">Perananmu</small>
        <h2 className="intro-role">{me.role}</h2>
        <FactionBadge faction={me.faction} label={me.faction_label} />
        <p className="intro-brief">{me.brief}</p>
        {me.allies.length > 0 && (
          <div className="intro-allies">
            <h4>Yang kamu kenal</h4>
            <ul>
              {me.allies.map((a) => (
                <li key={a.seat}><b>{a.seat}</b> {nameOf(a.seat)} — {a.role ?? '?'} <small>({a.label})</small></li>
              ))}
            </ul>
          </div>
        )}
        <p className="intro-wait">🌙 Malam pertama dimulai{left != null ? ` dalam ${left} detik` : ' sebentar lagi'}…</p>
        <Btn kind="primary" onClick={onClose}>Mengerti</Btn>
      </div>
    </div>
  );
}

export function Game({ view, act, now, code, offline, maxChat }: {
  view: RoomView; act: (b: ActInput) => Promise<RoomView>; now: () => number; code: string; offline: boolean; maxChat: number;
}) {
  const g = view.game!;
  const me = g.me!;
  const left = useCountdown(g.phase_ends_at, now);
  const theme = themeOf(g.phase);
  const dying = useJustDied(g.players);
  const [sheet, setSheet] = useState<'action' | 'info' | null>(null);
  const [tab, setTab] = useState<DockTab>('aksi');
  const [manual, setManual] = useState(false);              // dibuka pemain lewat ⚡ → tidak ditutup otomatis
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [activeId, setActiveId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [introHidden, setIntroHidden] = useState(false);
  const [fx, setFx] = useState<Record<number, CardFx>>({});
  const [flash, setFlash] = useState<{ key: number; icon: string; text: string; sub: string } | null>(null);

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
  useEffect(() => { if (g.phase !== 'intro') setIntroHidden(false); }, [g.phase]);

  /* Panel aksi terbuka otomatis setiap ada prompt baru yang menunggu; pemain bebas menutupnya. */
  const autoKey = `${phaseKey}|${open.map((p) => p.id).join(',')}`;
  const seen = useRef('');
  useEffect(() => {
    if (open.length && seen.current !== autoKey) {
      seen.current = autoKey;
      setSheet((s) => (s === 'info' ? s : 'action'));
      setTab('aksi');
      setManual(false);
      setActiveId(open[0].id);
    }
  }, [autoKey, open]);

  /* Semua sudah terkirim → tutup panel setelah sejenak, kecuali: pemain sedang mengubah pilihan, membaca Log Aksi, membukanya sendiri,
     atau masih ada prompt tekan-foto yang bisa diganti (foto tetap bisa ditekan selama malam). */
  const editing = Object.values(drafts).some((d) => d.editing);
  const tapLive = g.prompts.some((p) => isTap(p) && p.status === 'submitted');
  useEffect(() => {
    if (sheet !== 'action' || tab !== 'aksi' || manual || open.length > 0 || editing || tapLive) return;
    const t = setTimeout(() => setSheet((s) => (s === 'action' ? null : s)), 1400);
    return () => clearTimeout(t);
  }, [sheet, tab, manual, open.length, editing, tapLive]);

  /* Peralihan fase: kilatan judul fase + (opsional) isyarat audio pembuka malam pertama. */
  const phaseRef = useRef<{ key: string; phase: Phase } | null>(null);
  useEffect(() => {
    const prev = phaseRef.current;
    phaseRef.current = { key: phaseKey, phase: g.phase };
    if (!prev || prev.key === phaseKey) return;
    if (prev.phase === 'intro' && g.phase === 'night') void playCue('malam_tiba');
    if (g.phase === 'intro' || g.phase === 'finished') return;
    setFlash({ key: Date.now(), icon: PHASE_ICON[g.phase], text: g.phase_label, sub: `Hari ke-${g.day}` });
  }, [phaseKey, g.phase, g.phase_label, g.day]);
  useEffect(() => {
    if (!flash) return;
    const t = setTimeout(() => setFlash(null), 2300);
    return () => clearTimeout(t);
  }, [flash]);

  /* Pemberitahuan sekali saat aku gugur. */
  const wasAlive = useRef(me.alive);
  useEffect(() => {
    if (wasAlive.current && !me.alive) toast('Kamu gugur… kini kamu hanya bisa mengobrol di kanal Arwah.', 'info');
    wasAlive.current = me.alive;
  }, [me.alive]);

  /* Efek singkat di foto target saat aku mengirim aksi (hanya terlihat olehku — dihitung di klien). */
  const fxSeq = useRef(0);
  const fxTimers = useRef<Record<number, number>>({});
  useEffect(() => () => Object.values(fxTimers.current).forEach((t) => window.clearTimeout(t)), []);
  const showFx = (seats: number[], kind: string) => {
    setFx((prev) => {
      const next = { ...prev };
      for (const s of seats) next[s] = { kind, key: ++fxSeq.current };
      return next;
    });
    for (const s of seats) {
      window.clearTimeout(fxTimers.current[s]);
      fxTimers.current[s] = window.setTimeout(() => setFx((prev) => {
        const next = { ...prev };
        delete next[s];
        return next;
      }), 1600);
    }
  };

  /* Prompt yang sedang aktif di panel + draf-nya. Prompt tekan-foto yang sudah terkirim tetap bisa diganti. */
  const activePrompt: Prompt | undefined = sheet === 'action' && tab === 'aksi' ? (g.prompts.find((p) => p.id === activeId) ?? g.prompts[0]) : undefined;
  const baseDraft = (p: Prompt): Draft => drafts[p.id] ?? (p.status === 'submitted' && isTap(p) && !isInstant(p) ? editDraft(p) : emptyDraft(p));
  const armed = !!(activePrompt && isEditable(activePrompt, drafts[activePrompt.id]) && needsTargets(activePrompt, baseDraft(activePrompt)));

  const submit = async (p: Prompt, d: Draft, skip: boolean) => {
    setBusy(true);
    try {
      await act({ type: 'submit', prompt_id: p.id, option: skip ? null : d.option, targets: skip ? [] : d.targets, flags: skip ? [] : d.flags, skip });
      setDraft(p.id, null);
      if (!skip && p.kind !== 'vote') {
        const seats = d.targets.length ? d.targets : p.kind === 'confirm' ? [me.seat] : [];
        if (seats.length) showFx(seats, fxOf(p));
      }
    } catch (e) {
      toast((e as Error).message, 'error');
    } finally {
      setBusy(false);
    }
  };

  const tapPlayer = (seat: number) => {
    if (busy || !armed || !activePrompt || !activePrompt.targets.includes(seat)) return;
    const d = baseDraft(activePrompt);
    if (isInstant(activePrompt)) {
      if (activePrompt.status === 'submitted' && activePrompt.chosen?.targets[0] === seat) return;   // itu memang pilihannya sekarang
      void submit(activePrompt, { ...d, targets: [seat] }, false);                                    // satu ketukan = langsung terkirim
      return;
    }
    setDraft(activePrompt.id, toggleTarget(activePrompt, d, seat));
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

  /* ── Hiasan kartu: strip aksi ("BUNUH"/"VOTE"), tanda penyerang (Tim Jahat saja), pemilih (voting dibuka) ── */
  const strips: Record<number, CardStrip> = {};
  const ordered = activePrompt ? [activePrompt, ...g.prompts.filter((p) => p.id !== activePrompt.id)] : g.prompts;
  for (const p of ordered) {
    if (p.status === 'locked') continue;
    const d = drafts[p.id];
    const seats = d ? d.targets : (p.chosen?.targets ?? []);
    if (seats.length === 0) continue;
    const strip: CardStrip | null = isTap(p)
      ? { text: verbOf(p), tone: stripTone(p) }
      : p.kind === 'vote' && (d ? d.option : p.chosen?.option) === 'vote' ? { text: 'VOTE', tone: 'vote' } : null;
    if (!strip) continue;
    for (const s of seats) if (!strips[s]) strips[s] = strip;
  }
  const picked: number[] = activePrompt && !isInstant(activePrompt) ? (drafts[activePrompt.id]?.targets ?? activePrompt.chosen?.targets ?? []) : [];

  const marks: Record<number, number[]> = {};
  if (g.phase === 'night') for (const m of g.night_marks) (marks[m.to] ??= []).push(m.from);

  const v = g.voting;
  const voteMap: Record<number, number[]> | null = v && v.votes && v.stage !== 'voting' ? {} : null;
  if (voteMap && v?.votes) for (const x of v.votes) if (x.target != null) (voteMap[x.target] ??= []).push(x.voter);

  const cards = (from: number, to: number, side: 'left' | 'right') =>
    g.players.filter((p) => p.seat >= from && p.seat <= to).map((p, i) => {
      const targetable = armed && !!activePrompt?.targets.includes(p.seat);
      return (
        <PlayerCard key={p.seat} p={p} side={side} meRole={me.role_short}
                    selectable={targetable} selected={picked.includes(p.seat)} dim={armed && !targetable}
                    marks={marks[p.seat]} strip={strips[p.seat] ?? null} voters={voteMap?.[p.seat] ?? null} flipDelay={i * 110}
                    fx={fx[p.seat] ?? null} dying={dying.has(p.seat)} onTap={() => tapPlayer(p.seat)} />
      );
    });

  const chatClosed = g.phase === 'night' ? 'Obrolan ditutup (malam)' : 'Obrolan ditutup';
  const low = left != null && left <= 10;

  const toggleAction = () => {
    if (sheet === 'action') { setSheet(null); setManual(false); return; }
    setManual(true);
    setTab('aksi');
    setSheet('action');
    if (!g.prompts.some((p) => p.id === activeId) && g.prompts[0]) setActiveId(g.prompts[0].id);
  };

  return (
    <div className={`game theme-${theme}`}>
      <div className="scene"><SceneStack theme={theme} /></div>
      {flash && (
        <div key={flash.key} className="phase-flash" aria-hidden>
          <span className="pf-icon">{flash.icon}</span>
          <b>{flash.text}</b>
          <small>{flash.sub}</small>
        </div>
      )}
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
          {sheet === 'action' && (
            <ActionSheet prompts={g.prompts} actions={g.actions} players={g.players} drafts={drafts} setDraft={setDraft} activeId={activePrompt?.id ?? activeId}
                         setActiveId={setActiveId} busy={busy} tab={tab} setTab={setTab} onClose={() => { setSheet(null); setManual(false); }} onSubmit={submit} />
          )}
          <Feed chat={g.chat} log={g.log} meSeat={me.seat} />
        </section>
        <aside className="col right" aria-label="Pemain 7 sampai 11">{cards(7, 11, 'right')}</aside>
      </main>

      <ChatBar channels={g.chat_channels} max={maxChat} closedText={chatClosed}
               actionBadge={open.length} actionActive={open.length > 0 && sheet !== 'action'}
               onAction={toggleAction} onSend={send} />

      {sheet === 'info' && <InfoSheet game={g} onClose={() => setSheet(null)} />}
      {g.phase === 'intro' && !introHidden && <IntroOverlay g={g} left={left} onClose={() => setIntroHidden(true)} />}
      {leaving && (
        <Confirm title="Keluar dari permainan?" ok="Keluar" danger onOk={leave} onCancel={() => setLeaving(false)}
                 text="Pemain bot akan menggantikan posisimu dan kamu tidak bisa kembali ke permainan ini." />
      )}
      {offline && <div className="offline-bar" role="alert">Koneksi terputus. Mencoba tersambung lagi…</div>}
    </div>
  );
}

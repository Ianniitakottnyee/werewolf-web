import { useLayoutEffect, useRef, useState } from 'react';
import type { ActionEntry, PlayerView, Prompt } from '../types';
import { Btn } from '../ui';
import { canSubmit, type Draft, editDraft, emptyDraft, isEditable, needsTargets, rangeText } from './draft';
import { isInstant, isTap, phraseOf, verbOf } from './tap';

export type DockTab = 'aksi' | 'log';

const GROUP: Record<Prompt['group'], string> = { night: 'Malam', day: 'Siang', vote: 'Voting', post: 'Pasca voting', info: 'Info' };
const STATUS_ICON: Record<Prompt['status'], string> = { open: '●', submitted: '✓', locked: '🔒' };
const KIND_ICON: Record<string, string> = { act: '🎯', passive: '✨', vote: '🗳️' };

/** Log aksi pribadi: semua yang kamu lakukan dan efek pasif yang menimpamu, dikelompokkan per tahap. Hanya terlihat olehmu. */
function ActionLog({ actions }: { actions: ActionEntry[] }) {
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = box.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [actions.length]);
  const groups: { stage: string; items: ActionEntry[] }[] = [];
  for (const a of actions) {
    const last = groups[groups.length - 1];
    if (last && last.stage === a.stage) last.items.push(a);
    else groups.push({ stage: a.stage, items: [a] });
  }
  return (
    <div className="alog" ref={box} role="log" aria-label="Log aksi pribadi">
      {groups.length === 0 && <p className="muted">Belum ada aksi. Semua yang kamu lakukan dan efek pasif yang menimpamu dicatat di sini — hanya kamu yang bisa melihatnya.</p>}
      {groups.map((gr, i) => (
        <section key={i}>
          <h4>{gr.stage}</h4>
          <ul>
            {gr.items.map((a) => (
              <li key={a.id} className={a.kind}><i aria-hidden>{KIND_ICON[a.kind] ?? '•'}</i><span>{a.text}</span></li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

interface PaneProps {
  p: Prompt; prompts: Prompt[]; players: PlayerView[]; drafts: Record<string, Draft>; setDraft: (id: string, d: Draft | null) => void;
  setActiveId: (id: string) => void; busy: boolean; onSubmit: (p: Prompt, d: Draft, skip: boolean) => void;
}

/** Isi satu prompt. Diberi `key={p.id}` oleh pemanggil agar status "selengkapnya" ikut tersetel ulang saat berpindah prompt. */
function Pane({ p, prompts, players, drafts, setDraft, setActiveId, busy, onSubmit }: PaneProps) {
  const [more, setMore] = useState(false);
  const d = drafts[p.id] ?? emptyDraft(p);
  const editable = isEditable(p, drafts[p.id]);
  const tap = isTap(p);
  const instant = isInstant(p);
  const set = (patch: Partial<Draft>) => setDraft(p.id, { ...d, ...patch });
  const nameOf = (s: number) => `${s}. ${players.find((x) => x.seat === s)?.name ?? ''}`.trim();
  const chosenText = (): string => {
    const o = p.options.find((x) => x.value === p.chosen?.option);
    const t = (p.chosen?.targets ?? []).map(nameOf).join(', ');
    return [o?.label, t].filter(Boolean).join(' → ') || 'Dilewati';
  };
  const showTargets = editable && needsTargets(p, d);
  const picked = drafts[p.id] ? d.targets : (p.chosen?.targets ?? []);
  const sent = p.status === 'submitted' && !!p.chosen && p.chosen.targets.length > 0;
  const skipped = p.status === 'submitted' && !!p.chosen && p.chosen.targets.length === 0 && !p.chosen.option;
  const longDesc = p.desc.length > 84;

  return (
    <>
      {prompts.length > 1 && (
        <div className="ptabs" role="tablist" aria-label="Pilih aksi">
          {prompts.map((x) => (
            <button key={x.id} role="tab" aria-selected={x.id === p.id} className={`${x.id === p.id ? 'on' : ''} ${x.status}`} onClick={() => setActiveId(x.id)}>
              <i aria-hidden>{STATUS_ICON[x.status]}</i> {x.title}
            </button>
          ))}
        </div>
      )}
      <div className="dock-body">
        <div className="dock-title">
          <h3>{p.title}</h3>
          <span className="chip">{GROUP[p.group]}</span>
          {p.required && <span className="chip warn">Wajib</span>}
        </div>
        <p className={`dock-desc${more ? ' open' : ''}`}>{p.desc}</p>
        {longDesc && <button type="button" className="linklike" onClick={() => setMore((v) => !v)} aria-expanded={more}>{more ? 'Ringkas' : 'Selengkapnya'}</button>}
        {p.result && <div className="result-box">{p.result}</div>}

        {p.status === 'locked' && !p.result && <p className="state-line">🔒 Sudah digunakan{p.chosen ? `: ${chosenText()}` : '.'}</p>}

        {/* Sudah terkirim dan tidak bisa diganti dengan ketukan (bukan tekan-foto): tawarkan "Ubah pilihan" */}
        {p.status === 'submitted' && !editable && (
          <div className="state-line ok">
            <span>✓ Terkirim: {chosenText()}</span>
            <Btn kind="ghost" small onClick={() => setDraft(p.id, editDraft(p))}>Ubah pilihan</Btn>
          </div>
        )}

        {editable && (p.kind === 'choice' || p.kind === 'vote') && (
          <div className="options" role="radiogroup" aria-label="Pilihan">
            {p.options.map((o) => (
              <button key={o.value} role="radio" aria-checked={d.option === o.value} disabled={o.disabled} className={d.option === o.value ? 'on' : ''}
                      onClick={() => set({ option: o.value, targets: o.needs_target ? d.targets : [] })}>
                <b>{o.label}</b>{o.desc && <small>{o.desc}</small>}
              </button>
            ))}
          </div>
        )}

        {editable && p.flags.length > 0 && (
          <div className="flags">
            {p.flags.map((f) => (
              <label key={f.key} className={f.available ? '' : 'off'}>
                <input type="checkbox" disabled={!f.available} checked={d.flags.includes(f.key)}
                       onChange={(e) => set({ flags: e.target.checked ? [...d.flags, f.key] : d.flags.filter((k) => k !== f.key) })} />
                <span>{f.label}</span>
              </label>
            ))}
          </div>
        )}

        {showTargets && (
          <p className={`dock-hint${picked.length ? ' picked' : ''}`} aria-live="polite">
            {picked.length > 0 ? (
              <>
                {sent && instant ? '✓ Terkirim' : 'Dipilih'}: <b>{picked.map(nameOf).join(', ')}</b>
                <span className="muted"> · {instant ? 'ketuk foto lain untuk mengganti' : `${picked.length}/${Math.max(1, p.max)}`}</span>
              </>
            ) : (
              <>
                👆 Ketuk foto pemain {tap ? <>untuk {phraseOf(p)}</> : <>({rangeText(p)})</>}.
                {skipped && <span className="muted"> Saat ini: dilewati.</span>}
              </>
            )}
          </p>
        )}
        {showTargets && p.targets.length === 0 && <p className="muted">Tidak ada target yang tersedia.</p>}
      </div>

      {editable && (
        <div className="dock-foot">
          {p.kind === 'confirm' ? (
            <>
              <Btn kind="primary" busy={busy} onClick={() => onSubmit(p, d, false)}>Gunakan</Btn>
              {!p.required && <Btn kind="ghost" busy={busy} onClick={() => onSubmit(p, d, true)}>Lewati</Btn>}
            </>
          ) : (
            <>
              {!instant && (
                <Btn kind="primary" busy={busy} disabled={!canSubmit(p, d)} onClick={() => onSubmit(p, d, false)}>
                  {p.kind === 'vote' ? 'Kirim suara' : `Konfirmasi${tap ? ` ${verbOf(p).toLowerCase()}` : ''}`}
                </Btn>
              )}
              {!p.required && p.kind !== 'vote' && !skipped && (
                <Btn kind="ghost" busy={busy} onClick={() => onSubmit(p, d, true)}>{sent ? 'Batalkan' : 'Lewati'}</Btn>
              )}
              {drafts[p.id]?.editing && <Btn kind="ghost" onClick={() => setDraft(p.id, null)}>Batal</Btn>}
            </>
          )}
        </div>
      )}
    </>
  );
}

/**
 * Panel aksi ringkas ("dock") di kolom tengah — kedua kolom foto pemain tetap terlihat dan bisa ditekan.
 * Tab "Aksi" berisi keputusan yang bisa diambil sekarang; tab "Log Aksi" berisi catatan pribadi semua aksimu.
 */
export function ActionSheet(props: {
  prompts: Prompt[]; actions: ActionEntry[]; players: PlayerView[]; drafts: Record<string, Draft>; setDraft: (id: string, d: Draft | null) => void;
  activeId: string | null; setActiveId: (id: string) => void; busy: boolean; tab: DockTab; setTab: (t: DockTab) => void; onClose: () => void;
  onSubmit: (p: Prompt, d: Draft, skip: boolean) => void;
}) {
  const { prompts, actions, players, drafts, setDraft, activeId, setActiveId, busy, tab, setTab, onClose, onSubmit } = props;
  const p = prompts.find((x) => x.id === activeId) ?? prompts[0];
  const openCount = prompts.filter((x) => x.status === 'open').length;
  return (
    <section className={`dock${p && isTap(p) && tab === 'aksi' ? ' tapmode' : ''}`} role="dialog" aria-label="Aksi">
      <div className="dock-head">
        <div className="dock-tabs" role="tablist" aria-label="Menu aksi">
          <button role="tab" aria-selected={tab === 'aksi'} className={tab === 'aksi' ? 'on' : ''} onClick={() => setTab('aksi')}>
            Aksi{openCount > 0 && <i className="count">{openCount}</i>}
          </button>
          <button role="tab" aria-selected={tab === 'log'} className={tab === 'log' ? 'on' : ''} onClick={() => setTab('log')}>Log Aksi</button>
        </div>
        <button type="button" className="dock-x" onClick={onClose} aria-label="Tutup panel aksi">✕</button>
      </div>
      {tab === 'log' ? (
        <ActionLog actions={actions} />
      ) : p ? (
        <Pane key={p.id} p={p} prompts={prompts} players={players} drafts={drafts} setDraft={setDraft} setActiveId={setActiveId} busy={busy} onSubmit={onSubmit} />
      ) : (
        <div className="dock-body dock-empty">
          <p><b>Belum ada aksi sekarang.</b></p>
          <p className="muted">Kemampuan malam, siang, voting, dan pasca-voting muncul di sini saat tersedia. Riwayat semua aksimu ada di tab Log Aksi.</p>
        </div>
      )}
    </section>
  );
}

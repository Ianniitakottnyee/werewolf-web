import type { PlayerView, Prompt } from '../types';
import { Avatar, Btn } from '../ui';
import { canSubmit, type Draft, editDraft, emptyDraft, isEditable, needsTargets, rangeText, toggleTarget } from './draft';

const GROUP: Record<Prompt['group'], string> = { night: 'Malam', day: 'Siang', vote: 'Voting', post: 'Pasca voting', info: 'Info' };
const STATUS_ICON: Record<Prompt['status'], string> = { open: '●', submitted: '✓', locked: '🔒' };

export function ActionSheet(props: {
  prompts: Prompt[]; players: PlayerView[]; drafts: Record<string, Draft>; setDraft: (id: string, d: Draft | null) => void;
  activeId: string | null; setActiveId: (id: string) => void; busy: boolean; onClose: () => void;
  onSubmit: (p: Prompt, d: Draft, skip: boolean) => void;
}) {
  const { prompts, players, drafts, setDraft, activeId, setActiveId, busy, onClose, onSubmit } = props;
  const p = prompts.find((x) => x.id === activeId) ?? prompts[0];
  if (!p) return null;
  const d = drafts[p.id] ?? emptyDraft(p);
  const editable = isEditable(p, drafts[p.id]);
  const set = (patch: Partial<Draft>) => setDraft(p.id, { ...d, ...patch });
  const byName = (s: number) => players.find((x) => x.seat === s);
  const chosenText = (): string => {
    const o = p.options.find((x) => x.value === p.chosen?.option);
    const t = (p.chosen?.targets ?? []).map((s) => `${s}. ${byName(s)?.name ?? ''}`).join(', ');
    return [o?.label, t].filter(Boolean).join(' → ') || 'Dilewati';
  };
  const showTargets = editable && needsTargets(p, d);

  return (
    <div className="sheet" role="dialog" aria-label="Aksi">
      <button className="sheet-handle" onClick={onClose} aria-label="Tutup panel aksi"><span /></button>
      {prompts.length > 1 && (
        <div className="ptabs" role="tablist">
          {prompts.map((x) => (
            <button key={x.id} role="tab" aria-selected={x.id === p.id} className={`${x.id === p.id ? 'on' : ''} ${x.status}`} onClick={() => setActiveId(x.id)}>
              <i aria-hidden>{STATUS_ICON[x.status]}</i> {x.title}
            </button>
          ))}
        </div>
      )}
      <div className="sheet-body">
        <div className="sheet-title"><h3>{p.title}</h3><span className="chip">{GROUP[p.group]}</span>{p.required && <span className="chip warn">Wajib</span>}</div>
        <p className="muted">{p.desc}</p>
        {p.result && <div className="result-box">{p.result}</div>}

        {p.status === 'locked' && !p.result && <p className="state-line">🔒 Sudah digunakan{p.chosen ? `: ${chosenText()}` : '.'}</p>}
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
          <div className="targets">
            <p className="hint">Pilih {rangeText(p)} <span className="muted">({d.targets.length} dipilih · atau ketuk kartu)</span></p>
            <div className="tchips">
              {p.targets.map((s) => {
                const pl = byName(s);
                const on = d.targets.includes(s);
                return (
                  <button key={s} className={`tchip${on ? ' on' : ''}`} aria-pressed={on} onClick={() => setDraft(p.id, toggleTarget(p, d, s))}>
                    <Avatar emoji={pl?.avatar} seat={s} size={24} /><b>{s}</b><span>{pl?.name}</span>
                  </button>
                );
              })}
              {p.targets.length === 0 && <span className="muted">Tidak ada target yang tersedia.</span>}
            </div>
          </div>
        )}

      </div>
      {editable && (
        <div className="sheet-foot">
          <div className="sheet-actions">
            {p.kind === 'confirm' ? (
              <>
                <Btn kind="primary" busy={busy} onClick={() => onSubmit(p, d, false)}>Gunakan</Btn>
                {!p.required && <Btn kind="ghost" busy={busy} onClick={() => onSubmit(p, d, true)}>Lewati</Btn>}
              </>
            ) : (
              <>
                <Btn kind="primary" busy={busy} disabled={!canSubmit(p, d)} onClick={() => onSubmit(p, d, false)}>
                  {p.kind === 'vote' ? 'Kirim suara' : 'Konfirmasi'}
                </Btn>
                {!p.required && p.kind !== 'vote' && <Btn kind="ghost" busy={busy} onClick={() => onSubmit(p, d, true)}>Lewati</Btn>}
                {drafts[p.id]?.editing && <Btn kind="ghost" onClick={() => setDraft(p.id, null)}>Batal</Btn>}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

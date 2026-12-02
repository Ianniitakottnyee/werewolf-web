import { useMemo, useState } from 'react';
import { hp } from '../format';
import { useMeta } from '../meta';
import { navigate } from '../router';
import type { Faction, PatchEntry, PatchKind, PatchKindKey, PatchNotes, RoleCard } from '../types';
import { Btn, FactionBadge, Page, Spinner } from '../ui';

const TABS: { key: 'all' | Faction; label: string }[] = [
  { key: 'all', label: 'Semua' }, { key: 'good', label: 'Tim Baik' }, { key: 'evil', label: 'Tim Jahat' }, { key: 'neutral', label: 'Netral' },
];
const KIND_LABEL: Record<string, string> = { aktif: 'Aktif', pasif: 'Pasif', voting: 'Voting', kemenangan: 'Menang' };

/** Waktu patch ditampilkan dalam WIB agar sama untuk semua pemain. */
function fmtAt(iso: string): string {
  try {
    return new Date(iso).toLocaleString('id-ID', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Jakarta' }) + ' WIB';
  } catch {
    return iso;
  }
}

function PatchSym({ k }: { k: PatchKind | undefined }) {
  return <span className={`pn-sym ${k?.kind ?? 'adjust'}`} title={k?.label}>{k?.symbol ?? '~'}</span>;
}

function RoleItem({ r, patches, onPatch }: { r: RoleCard; patches: PatchEntry[]; onPatch: (role: string) => void }) {
  const [open, setOpen] = useState(false);
  const hasMore = !!r.althea_buff || r.notes.length > 0;
  const kinds = useMeta().meta?.patch_notes.kinds ?? [];
  const symbols = [...new Set(patches.map((p) => p.kind))];
  return (
    <article className={`role-card ${r.faction}`} id={`role-${r.name.replace(/\s+/g, '-')}`}>
      <header>
        <h3>{r.name}</h3>
        <FactionBadge faction={r.faction} label={r.faction_label} />
      </header>
      <div className="attrs" aria-label="Atribut">
        <span title="HP awal">❤ HP {hp(r.hp)}</span>
        <span title="HP maksimal">⬆ Maks {hp(r.max_hp)}</span>
        <span title="Bobot vote">🗳 Vote {r.votes}</span>
        {symbols.length > 0 && (
          <button className="pn-mini" onClick={() => onPatch(r.name)} title={`${patches.length} catatan perubahan untuk ${r.name}`}>
            {symbols.map((k) => <PatchSym key={k} k={kinds.find((x) => x.kind === k)} />)}
            <small>{patches.length}</small>
          </button>
        )}
      </div>
      <p className="tagline-s">{r.tagline}</p>
      <ul className="skills">
        {r.skills.map((s) => (
          <li key={s.name}>
            <div className="skill-h"><b>{s.name}</b><span className={`kind ${s.kind}`}>{KIND_LABEL[s.kind] ?? s.kind}</span></div>
            <p>{s.text}</p>
          </li>
        ))}
      </ul>
      {r.win_condition && (
        <div className="win-box"><b>🏆 Kondisi menang</b><p>{r.win_condition}</p></div>
      )}
      {hasMore && (
        <>
          <button className="linkish" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? 'Sembunyikan detail ▲' : 'Detail tambahan ▼'}</button>
          {open && (
            <div className="more">
              {r.althea_buff && <p><b>✨ Jika ditempeli Althea:</b> {r.althea_buff}</p>}
              {r.notes.map((n, i) => <p key={i} className="muted">ℹ {n}</p>)}
            </div>
          )}
        </>
      )}
      <button className="linkish" onClick={() => navigate(`/lore/${encodeURIComponent(r.name)}`)}>📖 Baca lore {r.name}</button>
    </article>
  );
}

/** Catatan perubahan: ▲ hijau = buff, ▼ merah = nerf, ~ abu-abu = penyesuaian, ► ungu = revamp. */
function PatchNotesView({ notes, role, setRole, onRole }: { notes: PatchNotes; role: string; setRole: (r: string) => void; onRole: (r: string) => void }) {
  const [kind, setKind] = useState<'all' | PatchKindKey>('all');
  const roles = useMemo(() => [...new Set(notes.entries.flatMap((e) => e.roles))].sort(), [notes]);
  const rows = notes.entries.filter((e) => (kind === 'all' || e.kind === kind) && (!role || e.roles.includes(role)));
  const k = (key: PatchKindKey) => notes.kinds.find((x) => x.kind === key);
  return (
    <>
      <p className="muted lead">Versi <b>{notes.version}</b> · {notes.entries.length} perubahan, yang terbaru di atas.</p>
      <div className="pn-legend" aria-label="Arti simbol">
        {notes.kinds.map((x) => (
          <span key={x.kind}><PatchSym k={x} /> {x.label}</span>
        ))}
      </div>
      <div className="tabs small" role="tablist" aria-label="Jenis perubahan">
        <button role="tab" aria-selected={kind === 'all'} className={kind === 'all' ? 'on' : ''} onClick={() => setKind('all')}>Semua</button>
        {notes.kinds.map((x) => (
          <button key={x.kind} role="tab" aria-selected={kind === x.kind} className={kind === x.kind ? 'on' : ''} onClick={() => setKind(x.kind)}>{x.symbol} {x.label}</button>
        ))}
      </div>
      <label className="field">
        <span>Peran</span>
        <select value={role} onChange={(e) => setRole(e.target.value)} aria-label="Filter peran">
          <option value="">Semua peran &amp; aturan umum</option>
          {roles.map((r) => <option key={r} value={r}>{r}</option>)}
        </select>
      </label>
      <ul className="pn-list">
        {rows.map((e) => (
          <li key={e.id} className={`pn-item ${e.kind}`}>
            <PatchSym k={k(e.kind)} />
            <div className="pn-body">
              <div className="pn-head"><b>{e.title}</b><time dateTime={e.at}>{fmtAt(e.at)}</time></div>
              {e.roles.length > 0 && (
                <div className="pn-roles">{e.roles.map((r) => <button key={r} className="chip" onClick={() => onRole(r)}>{r}</button>)}</div>
              )}
              <div className="pn-ba">
                <p className="pn-before"><small>Sebelum</small>[{e.before}]</p>
                <span className="pn-arrow" aria-hidden>→</span>
                <p className="pn-after"><small>Sesudah</small>[{e.after}]</p>
              </div>
            </div>
          </li>
        ))}
        {rows.length === 0 && <p className="muted center">Tidak ada perubahan yang cocok.</p>}
      </ul>
    </>
  );
}

export function Roles() {
  const { meta, error, retry } = useMeta();
  const [view, setView] = useState<'roles' | 'patch'>('roles');
  const [tab, setTab] = useState<'all' | Faction>('all');
  const [q, setQ] = useState('');
  const [patchRole, setPatchRole] = useState('');
  const list = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return (meta?.roles ?? []).filter((r) => (tab === 'all' || r.faction === tab) &&
      (!needle || r.name.toLowerCase().includes(needle) || r.tagline.toLowerCase().includes(needle) || r.skills.some((s) => s.name.toLowerCase().includes(needle))));
  }, [meta, tab, q]);

  if (error) return <Page title="Daftar Role"><div className="card center"><p>{error}</p><Btn onClick={retry}>Coba lagi</Btn></div></Page>;
  if (!meta) return <Page title="Daftar Role"><Spinner /></Page>;
  const count = (f: Faction) => meta.roles.filter((r) => r.faction === f).length;
  const notes = meta.patch_notes;
  const goPatch = (role: string) => { setPatchRole(role); setView('patch'); window.scrollTo({ top: 0 }); };
  const goRole = (role: string) => { setQ(role); setTab('all'); setView('roles'); window.scrollTo({ top: 0 }); };

  return (
    <Page title="Daftar Role" wide>
      <div className="tabs main-tabs" role="tablist">
        <button role="tab" aria-selected={view === 'roles'} className={view === 'roles' ? 'on' : ''} onClick={() => setView('roles')}>🎭 Role</button>
        <button role="tab" aria-selected={view === 'patch'} className={view === 'patch' ? 'on' : ''} onClick={() => setView('patch')}>
          📝 Patch Notes <em className="count">{notes.version}</em>
        </button>
      </div>

      {view === 'patch' ? (
        <PatchNotesView notes={notes} role={patchRole} setRole={setPatchRole} onRole={goRole} />
      ) : (
        <>
          <p className="muted lead">{meta.roles.length} role: {count('good')} Tim Baik, {count('evil')} Tim Jahat, {count('neutral')} Netral. Dalam satu permainan 11 pemain, tiap role muncul paling banyak satu kali.</p>
          <div className="tabs" role="tablist">
            {TABS.map((t) => (
              <button key={t.key} role="tab" aria-selected={tab === t.key} className={tab === t.key ? 'on' : ''} onClick={() => setTab(t.key)}>{t.label}</button>
            ))}
          </div>
          <input className="search" type="search" placeholder="Cari role atau skill…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Cari role" />
          <div className="role-grid">
            {list.map((r) => <RoleItem key={r.name} r={r} patches={notes.entries.filter((e) => e.roles.includes(r.name))} onPatch={goPatch} />)}
            {list.length === 0 && <p className="muted center">Tidak ada role yang cocok.</p>}
          </div>
        </>
      )}
    </Page>
  );
}

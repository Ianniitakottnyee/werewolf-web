import { useMemo, useState } from 'react';
import { hp } from '../format';
import { useMeta } from '../meta';
import type { Faction, RoleCard } from '../types';
import { Btn, FactionBadge, Page, Spinner } from '../ui';

const TABS: { key: 'all' | Faction; label: string }[] = [
  { key: 'all', label: 'Semua' }, { key: 'good', label: 'Tim Baik' }, { key: 'evil', label: 'Tim Jahat' }, { key: 'neutral', label: 'Netral' },
];
const KIND_LABEL: Record<string, string> = { aktif: 'Aktif', pasif: 'Pasif', voting: 'Voting', kemenangan: 'Menang' };

function RoleItem({ r }: { r: RoleCard }) {
  const [open, setOpen] = useState(false);
  const hasMore = !!r.althea_buff || r.notes.length > 0;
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
    </article>
  );
}

export function Roles() {
  const { meta, error, retry } = useMeta();
  const [tab, setTab] = useState<'all' | Faction>('all');
  const [q, setQ] = useState('');
  const list = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return (meta?.roles ?? []).filter((r) => (tab === 'all' || r.faction === tab) &&
      (!needle || r.name.toLowerCase().includes(needle) || r.tagline.toLowerCase().includes(needle) || r.skills.some((s) => s.name.toLowerCase().includes(needle))));
  }, [meta, tab, q]);

  if (error) return <Page title="Daftar Role"><div className="card center"><p>{error}</p><Btn onClick={retry}>Coba lagi</Btn></div></Page>;
  if (!meta) return <Page title="Daftar Role"><Spinner /></Page>;
  const count = (f: Faction) => meta.roles.filter((r) => r.faction === f).length;

  return (
    <Page title="Daftar Role" wide>
      <p className="muted lead">{meta.roles.length} role: {count('good')} Tim Baik, {count('evil')} Tim Jahat, {count('neutral')} Netral. Dalam satu permainan 11 pemain, tiap role muncul paling banyak satu kali.</p>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.key} role="tab" aria-selected={tab === t.key} className={tab === t.key ? 'on' : ''} onClick={() => setTab(t.key)}>{t.label}</button>
        ))}
      </div>
      <input className="search" type="search" placeholder="Cari role atau skill…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Cari role" />
      <div className="role-grid">
        {list.map((r) => <RoleItem key={r.name} r={r} />)}
        {list.length === 0 && <p className="muted center">Tidak ada role yang cocok.</p>}
      </div>
    </Page>
  );
}

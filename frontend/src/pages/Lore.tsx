import { useEffect, useMemo, useState } from 'react';
import { api } from '../api';
import { navigate } from '../router';
import type { Faction, LoreChapter, LoreDoc, LoreRole } from '../types';
import { Btn, FactionBadge, Page, Spinner } from '../ui';

let cache: LoreDoc | null = null;

function useLore() {
  const [lore, setLore] = useState<LoreDoc | null>(cache);
  const [error, setError] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    if (cache) return;
    let live = true;
    setError(null);
    api.lore().then((d) => { cache = d; if (live) setLore(d); }).catch((e: Error) => live && setError(e.message));
    return () => { live = false; };
  }, [n]);
  return { lore, error, retry: () => setN((x) => x + 1) };
}

const ARROW: Record<string, string> = { '>': '→', '<': '←', '<>': '↔' };
const GENDER: Record<string, string> = { L: '♂ Laki-laki', P: '♀ Perempuan' };
const roleLink = (name: string) => `/lore/${encodeURIComponent(name)}`;

function Chapter({ c }: { c: LoreChapter }) {
  const blocks: ({ t: 'p'; text: string } | { t: 'ul'; items: string[] })[] = [];
  for (const it of c.items) {
    if (it.type === 'bullet') {
      const last = blocks[blocks.length - 1];
      if (last && last.t === 'ul') last.items.push(it.text);
      else blocks.push({ t: 'ul', items: [it.text] });
    } else blocks.push({ t: 'p', text: it.text });
  }
  return (
    <section className="card lore-ch">
      <p className="eyebrow">{c.label}</p>
      <h2 className="h2">{c.title}</h2>
      {blocks.map((b, i) => b.t === 'p'
        ? <p key={i} className="lore-p">{b.text}</p>
        : <ul key={i}>{b.items.map((x, j) => <li key={j}>{x}</li>)}</ul>)}
    </section>
  );
}

function RelName({ name, isRole }: { name: string; isRole: boolean }) {
  return isRole
    ? <button className="lore-link" onClick={() => navigate(roleLink(name))}>{name}</button>
    : <b>{name}</b>;
}

function RoleLore({ r, lore }: { r: LoreRole; lore: LoreDoc }) {
  const roleNames = useMemo(() => new Set(lore.roles.map((x) => x.name)), [lore]);
  return (
    <>
      <section className={`card lore-role ${r.faction}`}>
        <div className="row between">
          <h2 className="h2">{r.name}</h2>
          <FactionBadge faction={r.faction} />
        </div>
        {GENDER[r.gender] && <p className="muted small-t">{GENDER[r.gender]}</p>}
        {r.paragraphs.map((p, i) => <p key={i} className="lore-p">{p}</p>)}
        <div className="row gap wrap">
          <Btn kind="ghost" small onClick={() => navigate('/roles')}>🎭 Lihat skill di Daftar Role</Btn>
        </div>
      </section>

      {r.relations.length > 0 && (
        <section className="card">
          <h2 className="h2">Relasi</h2>
          <ul className="lore-rel">
            {r.relations.map((x, i) => (
              <li key={i}>
                <span className={`lore-dir d${x.dir.length}`} title={lore.relation_legend[x.dir === '>' ? 0 : x.dir === '<' ? 1 : 2]}>{ARROW[x.dir] ?? x.dir}</span>
                <div>
                  <div className="lore-rel-h"><RelName name={x.target} isRole={x.target_is_role && roleNames.has(x.target)} /> <span className="kind aktif">{x.rel}</span></div>
                  <p>{x.sentence}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {r.mentioned_by.length > 0 && (
        <section className="card">
          <h2 className="h2">Disebut oleh peran lain</h2>
          <ul className="lore-rel">
            {r.mentioned_by.map((x, i) => (
              <li key={i}>
                <span className="lore-dir" title="Peran lain menyebut peran ini">{x.dir === '<' ? '←' : '→'}</span>
                <div>
                  <div className="lore-rel-h"><RelName name={x.from} isRole={roleNames.has(x.from)} /> <span className="kind pasif">{x.rel}</span></div>
                  <p>{x.sentence}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="card lore-legend">
        <h2 className="h2">Cara membaca relasi</h2>
        <ul>{lore.relation_legend.map((l) => <li key={l}>{l}</li>)}</ul>
      </section>
    </>
  );
}

const FACTION_TABS: { key: 'all' | Faction; label: string }[] = [
  { key: 'all', label: 'Semua' }, { key: 'good', label: 'Tim Baik' }, { key: 'evil', label: 'Tim Jahat' }, { key: 'neutral', label: 'Netral' },
];

/** Menu Lore: kisah desa (Bagian I–II) dan lore tiap peran lengkap dengan relasinya. Rute /lore dan /lore/:role. */
export function Lore({ role }: { role: string | null }) {
  const { lore, error, retry } = useLore();
  const [tab, setTab] = useState<'story' | 'roles'>('story');
  const [fac, setFac] = useState<'all' | Faction>('all');
  const [q, setQ] = useState('');

  if (error) return <Page title="Lore"><div className="card center"><p>{error}</p><Btn onClick={retry}>Coba lagi</Btn></div></Page>;
  if (!lore) return <Page title="Lore"><Spinner /></Page>;

  if (role) {
    const r = lore.roles.find((x) => x.name === role);
    return (
      <Page title={r ? `Lore: ${r.name}` : 'Lore'} back="/lore" wide>
        {r ? <RoleLore r={r} lore={lore} /> : <div className="card center"><p>Peran “{role}” tidak ditemukan di Lore.</p><Btn onClick={() => navigate('/lore')}>Kembali</Btn></div>}
      </Page>
    );
  }

  const needle = q.trim().toLowerCase();
  const groups = lore.factions
    .filter((f) => fac === 'all' || f.key === fac)
    .map((f) => ({ ...f, roles: f.roles.filter((n) => !needle || n.toLowerCase().includes(needle)) }))
    .filter((f) => f.roles.length > 0);

  return (
    <Page title="Lore & Kisah Desa" wide>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'story'} className={tab === 'story' ? 'on' : ''} onClick={() => setTab('story')}>📖 Kisah Desa</button>
        <button role="tab" aria-selected={tab === 'roles'} className={tab === 'roles' ? 'on' : ''} onClick={() => setTab('roles')}>🎭 Peran &amp; Relasi</button>
      </div>

      {tab === 'story' && lore.story.map((c) => <Chapter key={c.label} c={c} />)}

      {tab === 'roles' && (
        <>
          <p className="muted lead">Ketuk peran untuk membaca latar belakangnya, siapa saja yang berhubungan dengannya, dan bagaimana mereka saling memandang.</p>
          <div className="tabs small" role="tablist">
            {FACTION_TABS.map((t) => (
              <button key={t.key} role="tab" aria-selected={fac === t.key} className={fac === t.key ? 'on' : ''} onClick={() => setFac(t.key)}>{t.label}</button>
            ))}
          </div>
          <input className="search" type="search" placeholder="Cari peran…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Cari peran" />
          {groups.map((f) => (
            <section key={f.key} className={`card lore-group ${f.key}`}>
              <h2 className="h2">{f.label} <span className="muted small-t">({f.roles.length})</span></h2>
              <div className="lore-chips">
                {f.roles.map((n) => (
                  <button key={n} className={`lore-chip ${f.key}`} onClick={() => navigate(roleLink(n))}>{n}</button>
                ))}
              </div>
            </section>
          ))}
          {groups.length === 0 && <p className="muted center">Tidak ada peran yang cocok.</p>}
        </>
      )}
    </Page>
  );
}

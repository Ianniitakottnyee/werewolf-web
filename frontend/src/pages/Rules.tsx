import { navigate } from '../router';
import { useMeta } from '../meta';
import type { RuleSection } from '../types';
import { Btn, Page, Spinner } from '../ui';

function Section({ s, tone }: { s: RuleSection; tone?: string }) {
  return (
    <section className={`card rule-sec ${tone ?? ''}`}>
      <h2 className="h2">{s.title}</h2>
      {s.intro && <p>{s.intro}</p>}
      <ul>{s.bullets.map((b, i) => <li key={i}>{b}</li>)}</ul>
    </section>
  );
}

export function Rules() {
  const { meta, error, retry } = useMeta();
  if (error) return <Page title="Aturan Game"><div className="card center"><p>{error}</p><Btn onClick={retry}>Coba lagi</Btn></div></Page>;
  if (!meta) return <Page title="Aturan Game"><Spinner /></Page>;
  const r = meta.rules;
  return (
    <Page title="Aturan Game" wide>
      <section className="card">
        <h2 className="h2">Siklus permainan</h2>
        {r.composition && <p className="muted">{r.composition}</p>}
        <ol className="cycle">
          {r.cycle.map((c, i) => (
            <li key={c.title}><span className="num">{i + 1}</span><div><b>{c.title}</b><p>{c.text}</p></div></li>
          ))}
        </ol>
        <p className="muted">Siklus berulang (malam → pagi → diskusi → voting → pasca voting) sampai ada pihak yang memenuhi kondisi menang.</p>
      </section>
      <div className="two-col">
        <Section s={r.win_good} tone="good" />
        <Section s={r.win_evil} tone="evil" />
      </div>
      <section className="card rule-sec neutral">
        <h2 className="h2">Tim Netral</h2>
        <p>{r.neutral_note}</p>
        <Btn kind="ghost" onClick={() => navigate('/roles')}>Lihat kondisi menang tiap role netral →</Btn>
      </section>
      <div className="two-col">
        <Section s={r.damage} />
        <Section s={r.voting} />
      </div>
      {r.hp_note && <section className="card"><h2 className="h2">Tentang HP</h2><p>{r.hp_note}</p></section>}
      <section className="card">
        <h2 className="h2">Tips</h2>
        <ul>{r.tips.map((t, i) => <li key={i}>{t}</li>)}</ul>
      </section>
    </Page>
  );
}

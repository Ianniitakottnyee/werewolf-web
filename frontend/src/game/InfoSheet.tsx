import { useState } from 'react';
import { hp } from '../format';
import { session } from '../session';
import type { GameView, LogEntry } from '../types';
import { FactionBadge, Modal } from '../ui';

type Tab = 'role' | 'notes' | 'log' | 'help';
const TABS: [Tab, string][] = [['role', 'Peranku'], ['notes', 'Catatan'], ['log', 'Riwayat'], ['help', 'Bantuan']];
const KIND: Record<string, string> = { aktif: 'Aktif', pasif: 'Pasif', voting: 'Voting', kemenangan: 'Menang' };

const HELP: Record<string, string> = {
  intro: 'Pembagian peran: baca perananmu dan siapa yang kamu kenal. Malam pertama dimulai sesaat lagi.',
  night: 'Malam: gunakan kemampuanmu lewat tombol ⚡. Semua aksi dihitung bersamaan saat malam berakhir.',
  morning: 'Pagi: kejadian semalam diumumkan. Role pemain yang gugur ikut terungkap.',
  discussion: 'Diskusi: bicara dan cari tahu siapa Tim Jahat. Pemain yang gugur hanya bisa mengobrol di kanal Arwah.',
  voting: 'Voting: pilih satu pemain untuk dieliminasi, atau skip / tidak memilih. Pilihan bisa diubah sampai waktu habis.',
  vote_review: 'Hasil suara dibuka. Beberapa role punya kemampuan khusus pada saat ini.',
  vote_result: 'Hasil voting diumumkan. Jika suara tertinggi tidak lebih besar dari jumlah skip, tidak ada yang dikeluarkan.',
  post_vote: 'Menjelang malam. Beberapa role punya aksi pasca voting.',
  finished: 'Permainan selesai.',
};

function Log({ log }: { log: LogEntry[] }) {
  const days = [...new Set(log.map((e) => e.day))];
  return (
    <div className="logview">
      {days.map((d) => (
        <section key={d}>
          <h4>Hari ke-{d}</h4>
          <ul>{log.filter((e) => e.day === d).map((e) => <li key={e.id} className={e.kind}>{e.kind === 'private' ? '🔒 ' : ''}{e.text}</li>)}</ul>
        </section>
      ))}
      {log.length === 0 && <p className="muted">Belum ada kejadian.</p>}
    </div>
  );
}

export function InfoSheet({ game, onClose }: { game: GameView; onClose: () => void }) {
  const [tab, setTab] = useState<Tab>('role');
  const [sound, setSound] = useState(session.sound());
  const me = game.me;
  if (!me) return null;
  const pct = Math.max(0, Math.min(100, (me.hp / (me.max_hp || 1)) * 100));
  return (
    <Modal title={`Hari ke-${game.day}`} onClose={onClose} wide>
      <div className="tabs small" role="tablist">
        {TABS.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>
            {label}{k === 'notes' && me.notes.length > 0 && <i className="count">{me.notes.length}</i>}
          </button>
        ))}
      </div>

      {tab === 'role' && (
        <div className="me-panel">
          <div className="me-head">
            <h2>{me.role}</h2><FactionBadge faction={me.faction} label={me.faction_label} />
          </div>
          <p className="muted">{me.brief}</p>
          <div className="hpbar" role="img" aria-label={`HP ${hp(me.hp)} dari ${hp(me.max_hp)}`}>
            <i style={{ width: `${pct}%` }} /><span>♥ {hp(me.hp)} / {hp(me.max_hp)}</span>
          </div>
          <div className="attrs"><span>🗳 Bobot vote {me.votes}</span><span>{me.alive ? '🟢 Hidup' : '⚫ Gugur'}</span></div>
          {me.chips.length > 0 && <div className="chips">{me.chips.map((c, i) => <span key={i} className={`chip ${c.tone}`}>{c.label}</span>)}</div>}
          {me.allies.length > 0 && (
            <div className="allies"><h4>Yang kamu ketahui</h4>
              <ul>{me.allies.map((a) => <li key={a.seat}><b>{a.seat}</b> {game.players.find((p) => p.seat === a.seat)?.name} — {a.role ?? '?'} <small>({a.label})</small></li>)}</ul>
            </div>
          )}
          <h4>Kemampuan</h4>
          <ul className="skills">
            {me.skills.map((s) => (
              <li key={s.name}>
                <div className="skill-h"><b>{s.name}</b><span className={`kind ${s.kind}`}>{KIND[s.kind] ?? s.kind}</span>{s.uses_left != null && <span className="chip">Sisa {s.uses_left}×</span>}</div>
                <p>{s.text}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {tab === 'notes' && (
        <div className="notes">
          {me.notes.length === 0 && <p className="muted">Belum ada catatan. Hasil kemampuan informasi (mis. Penerawangan) muncul di sini dan hanya terlihat olehmu.</p>}
          {me.notes.map((n) => <div key={n.id} className={`note ${n.kind}`}>🔒 {n.text}</div>)}
        </div>
      )}

      {tab === 'log' && <Log log={game.log} />}

      {tab === 'help' && (
        <div className="help">
          <p><b>{game.phase_label}.</b> {HELP[game.phase]}</p>
          <p className="muted">Nomor di kartu = nomor kursi. Kartu emas = kamu. Tanda ✝ = gugur. HP pemain lain disembunyikan agar role tidak bocor.</p>
          <label className="flags sound-toggle">
            <span className="row gap"><input type="checkbox" checked={sound} onChange={(e) => { setSound(e.target.checked); session.setSound(e.target.checked); }} /> 🔊 Suara &amp; isyarat audio (bila berkas audionya tersedia)</span>
          </label>
          <p><a href="#/rules" target="_blank" rel="noreferrer">Aturan lengkap ↗</a> · <a href="#/roles" target="_blank" rel="noreferrer">Daftar role ↗</a> · <a href="#/lore" target="_blank" rel="noreferrer">Lore ↗</a></p>
        </div>
      )}
    </Modal>
  );
}

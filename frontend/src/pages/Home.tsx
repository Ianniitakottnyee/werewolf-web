import { navigate } from '../router';
import { session } from '../session';
import { Btn } from '../ui';

export function Home() {
  const last = session.last();
  return (
    <div className="home">
      <div className="home-scene" aria-hidden>
        <svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMax meet">
          <defs>
            <radialGradient id="hmoon" cx="50%" cy="50%" r="50%">
              <stop offset="0" stopColor="#fffbe6" stopOpacity=".9" /><stop offset=".5" stopColor="#cfe6ff" stopOpacity=".35" /><stop offset="1" stopColor="#9cc9ff" stopOpacity="0" />
            </radialGradient>
          </defs>
          <g fill="#fff" opacity=".8">
            {[[30, 40], [80, 90], [120, 30], [310, 36], [350, 84], [262, 22], [60, 150], [346, 150]].map(([x, y], i) => <circle key={i} cx={x} cy={y} r={i % 2 ? 1.2 : 1.8} />)}
          </g>
          <circle cx="200" cy="120" r="135" fill="url(#hmoon)" />
          <circle cx="200" cy="120" r="70" fill="#f4f9ff" />
          <g fill="#d6e6f8"><circle cx="178" cy="100" r="9" /><circle cx="224" cy="144" r="12" /><circle cx="206" cy="88" r="5" /></g>
          <g fill="#050a2a">
            <path d="M60 60c10-8 20-8 28 2-8-2-14 0-18 6-2-4-6-6-10-8z" /><path d="M318 74c8-6 16-6 22 2-6-1-10 1-14 5-1-3-4-5-8-7z" />
            <path transform="translate(122 109) scale(.85)" d="M26 176 C28 162 42 152 54 148 C52 132 62 118 78 110 C90 102 98 90 101 76 C103 64 105 56 107 48 L104 26 L115 38 L118 24 L124 38 C134 30 146 22 158 16 C154 24 147 28 140 31 C146 34 152 36 150 41 C143 42 133 46 128 54 C124 66 126 84 129 100 C131 130 128 158 128 180 L58 180 C42 182 28 182 26 176 Z" />
            <path d="M0 262C60 246 120 262 200 258 280 254 340 244 400 258V300H0z" />
            <path d="M14 270V236l-9 0 17-30 -8 0 15-26 15 26-8 0 17 30-9 0v34z" /><path d="M356 266v-30h-9l16-28h-7l14-24 14 24h-7l16 28h-9v30z" />
          </g>
        </svg>
      </div>
      <div className="home-inner">
        <p className="eyebrow">Edisi 11 Pemain</p>
        <h1 className="logo">Were<span>wolf</span></h1>
        <p className="tagline">Main bareng teman lewat tautan undangan. Slot yang kosong diisi bot.</p>
        <nav className="home-menu" aria-label="Menu utama">
          <Btn kind="primary" block onClick={() => navigate('/start')}>▶ Mulai</Btn>
          <Btn kind="ghost" block onClick={() => navigate('/roles')}>🎭 Daftar Role</Btn>
          <Btn kind="ghost" block onClick={() => navigate('/lore')}>📖 Lore &amp; Kisah Desa</Btn>
          <Btn kind="ghost" block onClick={() => navigate('/history')}>🕘 Riwayat Pertandingan</Btn>
          <Btn kind="ghost" block onClick={() => navigate('/rules')}>📜 Aturan Game</Btn>
          {last && <Btn kind="gold" block onClick={() => navigate(`/room/${last}`)}>↩ Lanjutkan ruang {last}</Btn>}
        </nav>
        <p className="foot">6 Tim Baik · 3 Tim Jahat · 2 Netral — 30 role, tanpa duplikat</p>
      </div>
    </div>
  );
}

import { useEffect, useState } from 'react';
import type { Phase } from '../types';

export type Theme = 'night' | 'day' | 'dusk';
export const themeOf = (phase: Phase): Theme =>
  phase === 'morning' || phase === 'discussion' ? 'day' : phase === 'voting' || phase === 'vote_review' || phase === 'vote_result' || phase === 'post_vote' ? 'dusk' : 'night';

const STARS = [[40, 30], [90, 60], [300, 40], [345, 75], [130, 20], [260, 18], [215, 82], [20, 90], [370, 20]];

/** Ilustrasi latar atas (SVG murni, tanpa aset eksternal). `uid` membuat id gradien unik agar dua lapisan bisa saling memudar. */
export function Scene({ theme, uid = 0 }: { theme: Theme; uid?: number }) {
  const night = theme === 'night';
  const dusk = theme === 'dusk';
  const sky = night ? ['#2aa6d8', '#1a4fa3', '#0b1650'] : dusk ? ['#ff9a5a', '#7a3f9c', '#1c1450'] : ['#ffd38a', '#79c7f2', '#2b5fb8'];
  const bodyFill = night ? '#eaf6ff' : dusk ? '#ffe3c2' : '#fff4b8';
  const sil = night ? '#0b1a55' : dusk ? '#241552' : '#1d3f86';
  const cy = night ? 52 : dusk ? 96 : 88;
  return (
    <svg className="scene-svg" viewBox="0 0 390 200" preserveAspectRatio="xMidYMin slice" aria-hidden focusable="false">
      <defs>
        <linearGradient id={`sky${uid}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={sky[0]} /><stop offset=".62" stopColor={sky[1]} /><stop offset="1" stopColor={sky[2]} />
        </linearGradient>
        <radialGradient id={`glow${uid}`} cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor={bodyFill} stopOpacity=".95" /><stop offset=".5" stopColor={bodyFill} stopOpacity=".35" /><stop offset="1" stopColor={bodyFill} stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="390" height="200" fill={`url(#sky${uid})`} />
      {night && (
        <g fill="#fff">
          {STARS.map(([x, y], i) => <circle key={i} className="star" style={{ animationDelay: `${(i % 5) * 0.45}s` }} cx={x} cy={y} r={i % 2 ? 1.2 : 1.8} />)}
        </g>
      )}
      <g className="celestial">
        <circle cx="195" cy={cy} r="95" fill={`url(#glow${uid})`} />
        <circle cx="195" cy={cy} r={night ? 46 : 38} fill={bodyFill} />
        {night && <g fill="#cfe0f3"><circle cx="178" cy="40" r="7" /><circle cx="208" cy="66" r="9" /><circle cx="198" cy="34" r="4" /></g>}
      </g>
      {!night && (
        <g className="cloud" fill="#fff" opacity={dusk ? '.35' : '.85'}>
          <ellipse cx="70" cy="58" rx="34" ry="11" /><ellipse cx="96" cy="50" rx="22" ry="10" /><ellipse cx="320" cy="72" rx="38" ry="11" /><ellipse cx="342" cy="64" rx="20" ry="9" />
        </g>
      )}
      {night && (
        <g className="bats" fill="#050a2a">
          <path d="M150 22c8-7 16-6 22 3-6-2-10 0-13 4-2-3-5-5-9-7z" />
          <path d="M262 36c7-5 13-4 18 3-5-1-8 1-10 4-2-3-4-5-8-7z" />
          <path d="M214 14c5-4 9-3 12 2-3-1-6 0-7 3-1-2-3-4-5-5z" />
        </g>
      )}
      {/* dedaunan sudut */}
      <g fill={night ? '#0d5d73' : dusk ? '#3b2a6b' : '#2c8a6a'} opacity=".92">
        <ellipse cx="-4" cy="20" rx="46" ry="16" transform="rotate(35 -4 20)" /><ellipse cx="22" cy="6" rx="38" ry="12" transform="rotate(18 22 6)" />
        <ellipse cx="394" cy="18" rx="46" ry="16" transform="rotate(-35 394 18)" /><ellipse cx="368" cy="6" rx="38" ry="12" transform="rotate(-18 368 6)" />
      </g>
      {/* siluet kota */}
      <g fill={sil}>
        <path d="M0 200v-58l22-14 22 14v58z" /><rect x="60" y="150" width="34" height="50" /><path d="M56 150l21-16 21 16z" />
        <rect x="112" y="132" width="40" height="68" /><rect x="170" y="156" width="46" height="44" /><path d="M166 156l27-18 27 18z" />
        <rect x="236" y="138" width="36" height="62" /><path d="M290 200v-50l20-16 20 16v50z" /><rect x="346" y="146" width="44" height="54" />
      </g>
      {night && <g fill="#ffd45e"><rect x="124" y="146" width="7" height="9" rx="1" /><rect x="138" y="166" width="7" height="9" rx="1" /><rect x="184" y="172" width="6" height="8" rx="1" /><rect x="246" y="152" width="7" height="9" rx="1" /><rect x="362" y="160" width="7" height="9" rx="1" /><rect x="72" y="166" width="6" height="8" rx="1" /></g>}
    </svg>
  );
}

/**
 * Peralihan siklus hari yang halus: langit lama memudar ke langit baru (1,2 dtk) sementara bulan/matahari terbit dari bawah.
 * Lapisan lama dibuang setelah peralihan selesai.
 */
export function SceneStack({ theme }: { theme: Theme }) {
  const [layers, setLayers] = useState<{ theme: Theme; id: number }[]>([{ theme, id: 0 }]);
  useEffect(() => {
    setLayers((ls) => (ls[ls.length - 1].theme === theme ? ls : [ls[ls.length - 1], { theme, id: ls[ls.length - 1].id + 1 }]));
    const t = setTimeout(() => setLayers((ls) => (ls.length > 1 ? ls.slice(-1) : ls)), 1500);
    return () => clearTimeout(t);
  }, [theme]);
  return (
    <>
      {layers.map((l, i) => (
        <div key={l.id} className={`scene-layer${layers.length > 1 && i === layers.length - 1 ? ' fade-in' : ''}`}>
          <Scene theme={l.theme} uid={l.id} />
        </div>
      ))}
    </>
  );
}

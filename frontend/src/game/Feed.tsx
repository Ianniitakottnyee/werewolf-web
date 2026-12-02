import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { ChatMsg, LogEntry } from '../types';
import { Avatar } from '../ui';

type Item = { k: 'chat'; key: string; ts: number; m: ChatMsg } | { k: 'log'; key: string; ts: number; e: LogEntry };
const CH_LABEL: Record<string, string> = { evil: 'Tim Jahat', dead: 'Arwah' };

/**
 * Aliran obrolan + kejadian (log publik & catatan privat). Menempel ke bawah kecuali pemain menggulir ke atas.
 * Gelembung baru muncul dengan animasi "pop"; riwayat yang sudah ada saat layar dibuka tidak dianimasikan.
 */
export function Feed({ chat, log, meSeat }: { chat: ChatMsg[]; log: LogEntry[]; meSeat: number }) {
  const items = useMemo<Item[]>(() => {
    const all: Item[] = [
      ...chat.map((m): Item => ({ k: 'chat', key: `c${m.id}`, ts: m.ts, m })),
      ...log.map((e): Item => ({ k: 'log', key: `l${e.id}`, ts: e.ts, e })),
    ];
    all.sort((a, b) => a.ts - b.ts || (a.k === b.k ? 0 : a.k === 'log' ? -1 : 1));
    return all.slice(-160);
  }, [chat, log]);

  const [live, setLive] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setLive(true), 500);
    return () => clearTimeout(t);
  }, []);

  const box = useRef<HTMLDivElement>(null);
  const stick = useRef(true);
  const onScroll = () => {
    const el = box.current;
    if (el) stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 48;
  };
  useLayoutEffect(() => {
    const el = box.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [items]);

  return (
    <div className={`feed${live ? ' live' : ''}`} ref={box} onScroll={onScroll} role="log" aria-live="polite" aria-label="Obrolan dan kejadian">
      {items.map((it) =>
        it.k === 'chat' ? (
          <div key={it.key} className={`bubble ${it.m.channel}${it.m.seat === meSeat ? ' mine' : ''}`}>
            <span className="b-av">
              {it.m.seat != null && <span className="b-seat">{it.m.seat}</span>}
              <Avatar emoji={it.m.avatar} seat={it.m.seat ?? 1} size={28} />
            </span>
            <span className="b-body">
              {CH_LABEL[it.m.channel] && <small className="b-ch">{CH_LABEL[it.m.channel]}</small>}
              <span className="b-text">{it.m.text}</span>
            </span>
          </div>
        ) : (
          <div key={it.key} className={`ev ${it.e.kind}`}>
            {it.e.kind === 'private' && <span aria-hidden>🔒 </span>}
            {it.e.text}
          </div>
        ),
      )}
    </div>
  );
}

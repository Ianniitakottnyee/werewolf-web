import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from './api';
import type { ActBody, RoomView } from './types';

type Body<T> = T extends unknown ? Omit<T, 'token'> : never;
export type ActInput = Body<ActBody>;

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/**
 * Menyinkronkan state ruang lewat long-poll. Server otoritatif: klien hanya menampilkan `RoomView`
 * dan mengirim aksi lewat `act` (balasan `act` langsung memuat view terbaru).
 */
export function useRoom(code: string, token: string | null) {
  const [view, setView] = useState<RoomView | null>(null);
  const [offline, setOffline] = useState(false);
  const [gone, setGone] = useState(false);
  const offset = useRef(0); // server_time - jam klien (detik)
  const version = useRef(0);

  const apply = useCallback((v: RoomView) => {
    offset.current = v.server_time - Date.now() / 1000;
    version.current = v.version;
    setView(v);
    setOffline(false);
  }, []);

  useEffect(() => {
    let stop = false;
    const ctrl = new AbortController();
    version.current = 0;
    setView(null);
    setGone(false);
    (async () => {
      let fails = 0;
      while (!stop) {
        try {
          const r = await api.get(code, token, version.current, version.current ? 20 : 0, ctrl.signal);
          fails = 0;
          if ('unchanged' in r) {
            setOffline(false);
            continue;
          }
          apply(r);
        } catch (e) {
          if (stop || (e as Error).name === 'AbortError') return;
          if (e instanceof ApiError && e.status === 404) {
            setGone(true);
            return;
          }
          fails += 1;
          setOffline(true);
          await sleep(Math.min(5000, 600 * fails));
        }
      }
    })();
    return () => {
      stop = true;
      ctrl.abort();
    };
  }, [code, token, apply]);

  /** Waktu server saat ini (detik), untuk hitung mundur yang tidak terpengaruh jam perangkat. */
  const now = useCallback(() => Date.now() / 1000 + offset.current, []);

  const act = useCallback(
    async (body: ActInput): Promise<RoomView> => {
      const res = await api.act(code, { ...body, token: token ?? '' } as ActBody);
      apply(res.view);
      return res.view;
    },
    [code, token, apply],
  );

  return { view, offline, gone, now, act };
}

/** Sisa detik (dibulatkan ke atas) menuju `endsAt` (epoch server); null jika tanpa batas waktu. */
export function useCountdown(endsAt: number | null, now: () => number): number | null {
  const [, force] = useState(0);
  useEffect(() => {
    if (endsAt == null) return;
    const id = setInterval(() => force((n) => n + 1), 250);
    return () => clearInterval(id);
  }, [endsAt]);
  return endsAt == null ? null : Math.max(0, Math.ceil(endsAt - now()));
}

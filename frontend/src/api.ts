import type { ActBody, HistoryDetail, HistoryRow, JoinResult, LoreDoc, Meta, RoomView } from './types';

/** Basis URL API. Kosong = origin yang sama (produksi lewat asgi.py, atau dev lewat proxy Vite). */
const BASE: string = (globalThis as { WW_API_BASE?: string }).WW_API_BASE ?? '';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function req<T>(method: 'GET' | 'POST', path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}/api/play${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e;
    throw new ApiError('Tidak bisa terhubung ke server.', 0);
  }
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    /* body kosong / bukan JSON */
  }
  if (!res.ok) {
    const msg = (data as { error?: string } | null)?.error ?? `Permintaan gagal (${res.status}).`;
    throw new ApiError(msg, res.status);
  }
  return data as T;
}

export type PollResult = RoomView | { unchanged: true; version: number };

export const api = {
  meta: () => req<Meta>('GET', '/meta'),
  lore: () => req<LoreDoc>('GET', '/lore'),
  /** Riwayat pertandingan milik id perangkat ini (tanpa akun). */
  history: (client: string, limit = 50) =>
    req<{ matches: HistoryRow[] }>('GET', `/history?client=${encodeURIComponent(client)}&limit=${limit}`),
  historyDetail: (id: number, client: string) =>
    req<HistoryDetail>('GET', `/history/${id}?client=${encodeURIComponent(client)}`),
  create: (name: string, avatar: string, client?: string) => req<JoinResult>('POST', '/rooms', { name, avatar, client }),
  join: (code: string, name: string, avatar: string, token?: string | null, client?: string) =>
    req<JoinResult>('POST', `/rooms/${encodeURIComponent(code)}/join`, { name, avatar, token: token ?? undefined, client }),
  get: (code: string, token: string | null, since: number, wait: number, signal?: AbortSignal) =>
    req<PollResult>(
      'GET',
      `/rooms/${encodeURIComponent(code)}?token=${encodeURIComponent(token ?? '')}&since=${since}&wait=${wait}`,
      undefined,
      signal,
    ),
  act: (code: string, body: ActBody) =>
    req<{ ok: true; view: RoomView }>('POST', `/rooms/${encodeURIComponent(code)}/act`, body),
};

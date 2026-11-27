import { useEffect, useState } from 'react';
import { api } from './api';
import type { Meta } from './types';

let cache: Meta | null = null;
let pending: Promise<Meta> | null = null;

export function loadMeta(): Promise<Meta> {
  if (cache) return Promise.resolve(cache);
  pending ??= api.meta().then((m) => (cache = m)).finally(() => (pending = null));
  return pending;
}

export function useMeta(): { meta: Meta | null; error: string | null; retry: () => void } {
  const [meta, setMeta] = useState<Meta | null>(cache);
  const [error, setError] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    setError(null);
    loadMeta().then((m) => live && setMeta(m)).catch((e: Error) => live && setError(e.message));
    return () => { live = false; };
  }, [n]);
  return { meta, error, retry: () => setN((x) => x + 1) };
}

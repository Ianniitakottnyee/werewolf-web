import { useEffect, useState } from 'react';

export type Route =
  | { name: 'home' }
  | { name: 'start' }
  | { name: 'roles' }
  | { name: 'rules' }
  | { name: 'lore'; role: string | null }
  | { name: 'history' }
  | { name: 'match'; id: number }
  | { name: 'join'; code: string }
  | { name: 'room'; code: string };

export function parse(hash: string): Route {
  const path = hash.replace(/^#/, '').split('?')[0].replace(/\/+$/, '') || '/';
  const [, a, b] = path.split('/');
  if (a === 'start') return { name: 'start' };
  if (a === 'roles') return { name: 'roles' };
  if (a === 'rules') return { name: 'rules' };
  if (a === 'lore') return { name: 'lore', role: b ? decodeURIComponent(b) : null };
  if (a === 'history' && b && /^\d+$/.test(b)) return { name: 'match', id: Number(b) };
  if (a === 'history') return { name: 'history' };
  if (a === 'join' && b) return { name: 'join', code: decodeURIComponent(b).toUpperCase() };
  if (a === 'room' && b) return { name: 'room', code: decodeURIComponent(b).toUpperCase() };
  return { name: 'home' };
}

export function navigate(path: string, replace = false): void {
  const target = '#' + path;
  if (replace) history.replaceState(null, '', target);
  else if (location.hash !== target) location.hash = target;
  window.dispatchEvent(new HashChangeEvent('hashchange'));
}

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(() => parse(location.hash));
  useEffect(() => {
    const on = () => setRoute(parse(location.hash));
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  return route;
}

export function inviteLink(code: string): string {
  return `${location.origin}${location.pathname}#/join/${code}`;
}

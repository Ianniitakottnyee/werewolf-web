import { type ReactNode, useEffect, useState } from 'react';
import { navigate } from './router';
import { seatHue } from './format';
import type { Faction } from './types';

/* ───────────── Toast ───────────── */
interface ToastItem { id: number; text: string; tone: 'info' | 'error' | 'ok' }
let items: ToastItem[] = [];
let seq = 0;
const subs = new Set<() => void>();
const emit = () => subs.forEach((f) => f());

export function toast(text: string, tone: ToastItem['tone'] = 'info'): void {
  const id = ++seq;
  items = [...items.slice(-2), { id, text, tone }];
  emit();
  setTimeout(() => {
    items = items.filter((t) => t.id !== id);
    emit();
  }, tone === 'error' ? 4500 : 3000);
}

export function ToastHost() {
  const [, force] = useState(0);
  useEffect(() => {
    const f = () => force((n) => n + 1);
    subs.add(f);
    return () => void subs.delete(f);
  }, []);
  return (
    <div className="toasts" role="status" aria-live="polite">
      {items.map((t) => (
        <div key={t.id} className={`toast ${t.tone}`}>{t.text}</div>
      ))}
    </div>
  );
}

/* ───────────── Tombol & umum ───────────── */
export function Btn(props: {
  children: ReactNode; onClick?: () => void; kind?: 'primary' | 'gold' | 'ghost' | 'danger' | 'green';
  disabled?: boolean; busy?: boolean; block?: boolean; small?: boolean; title?: string; type?: 'button' | 'submit'; className?: string;
}) {
  const { children, onClick, kind = 'primary', disabled, busy, block, small, title, type = 'button', className = '' } = props;
  return (
    <button
      type={type} title={title} onClick={onClick} disabled={disabled || busy} aria-busy={busy || undefined}
      className={`btn ${kind}${block ? ' block' : ''}${small ? ' small' : ''}${busy ? ' busy' : ''} ${className}`}
    >
      {children}
    </button>
  );
}

export function Avatar({ emoji, seat, size = 44 }: { emoji: string | null | undefined; seat: number; size?: number }) {
  return (
    <span className="avatar" style={{ width: size, height: size, fontSize: size * 0.58, ['--h' as string]: seatHue(seat) }} aria-hidden>
      {emoji || '👤'}
    </span>
  );
}

export function FactionBadge({ faction, label }: { faction: Faction; label?: string }) {
  const text = label ?? { good: 'Tim Baik', evil: 'Tim Jahat', neutral: 'Netral' }[faction];
  return <span className={`fbadge ${faction}`}>{text}</span>;
}

export function Spinner({ text = 'Memuat…' }: { text?: string }) {
  return (
    <div className="spinner-wrap" role="status">
      <div className="spinner" />
      <p>{text}</p>
    </div>
  );
}

/* ───────────── Modal ───────────── */
export function Modal({ title, onClose, children, wide }: { title?: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const on = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', on);
    return () => window.removeEventListener('keydown', on);
  }, [onClose]);
  return (
    <div className="modal-back" onClick={onClose}>
      <div className={`modal${wide ? ' wide' : ''}`} role="dialog" aria-modal="true" aria-label={title} onClick={(e) => e.stopPropagation()}>
        {title && (
          <div className="modal-head">
            <h3>{title}</h3>
            <button className="icon-btn" onClick={onClose} aria-label="Tutup">✕</button>
          </div>
        )}
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
}

export function Confirm(props: { title: string; text: string; ok: string; cancel?: string; danger?: boolean; onOk: () => void; onCancel: () => void }) {
  return (
    <Modal title={props.title} onClose={props.onCancel}>
      <p className="muted">{props.text}</p>
      <div className="row end gap">
        <Btn kind="ghost" onClick={props.onCancel}>{props.cancel ?? 'Batal'}</Btn>
        <Btn kind={props.danger ? 'danger' : 'primary'} onClick={props.onOk}>{props.ok}</Btn>
      </div>
    </Modal>
  );
}

/* ───────────── Kerangka halaman statis ───────────── */
export function Page({ title, back = '/', children, wide }: { title: string; back?: string | null; children: ReactNode; wide?: boolean }) {
  return (
    <div className="page-bg">
      <div className={`page${wide ? ' wide' : ''}`}>
        <header className="page-head">
          {back !== null && (
            <button className="icon-btn back" onClick={() => navigate(back)} aria-label="Kembali">←</button>
          )}
          <h1>{title}</h1>
        </header>
        {children}
      </div>
    </div>
  );
}

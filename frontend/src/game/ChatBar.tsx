import { useEffect, useRef, useState } from 'react';

const EMOJI = ['😀', '😂', '🤣', '😅', '😉', '😎', '🤔', '🙄', '😬', '😱', '😡', '😭', '🥺', '🙏', '👍', '👎', '👀', '🔥', '💀', '🐺', '🌙', '🛡️', '🗡️', '🧪', '❓', '❗', '✅', '❌'];
const CH_NAME: Record<string, string> = { all: 'Semua', evil: 'Tim Jahat', dead: 'Arwah' };

export function ChatBar(props: {
  channels: ('all' | 'evil' | 'dead')[]; max: number; closedText: string; actionBadge: number; actionActive: boolean;
  onAction: () => void; onSend: (text: string, channel: 'all' | 'evil' | 'dead') => Promise<void>;
}) {
  const { channels, max, closedText, actionBadge, actionActive, onAction, onSend } = props;
  const [text, setText] = useState('');
  const [channel, setChannel] = useState<'all' | 'evil' | 'dead'>(channels[0] ?? 'all');
  const [emoji, setEmoji] = useState(false);
  const [sending, setSending] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const closed = channels.length === 0;

  useEffect(() => {
    if (channels.length && !channels.includes(channel)) setChannel(channels[0]);
  }, [channels, channel]);

  const send = async () => {
    const t = text.trim();
    if (!t || closed || sending) return;
    setSending(true);
    try {
      await onSend(t, channel);
      setText('');
      setEmoji(false);
    } catch {
      /* pesan galat ditampilkan oleh pemanggil */
    } finally {
      setSending(false);
      input.current?.focus();
    }
  };

  return (
    <div className="chatbar">
      {channels.length > 1 && (
        <div className="ch-pills" role="radiogroup" aria-label="Kanal obrolan">
          {channels.map((c) => (
            <button key={c} type="button" role="radio" aria-checked={c === channel} className={`${c}${c === channel ? ' on' : ''}`} onClick={() => setChannel(c)}>{CH_NAME[c]}</button>
          ))}
        </div>
      )}
      {emoji && !closed && (
        <div className="emoji-pop" role="menu" aria-label="Pilih emoji">
          {EMOJI.map((e) => (
            <button key={e} type="button" role="menuitem" onClick={() => { setText((t) => (t + e).slice(0, max)); input.current?.focus(); }}>{e}</button>
          ))}
        </div>
      )}
      <div className="cb-row">
        <button type="button" className={`cb-btn action${actionActive ? ' pulse' : ''}`} onClick={onAction} aria-label="Aksi dan info peran">
          <span aria-hidden>⚡</span>
          {actionBadge > 0 && <i className="badge">{actionBadge}</i>}
        </button>
        <input
          ref={input} className="cb-input" value={text} maxLength={max} disabled={closed}
          placeholder={closed ? closedText : channel === 'evil' ? 'Pesan ke Tim Jahat…' : channel === 'dead' ? 'Pesan untuk sesama arwah…' : 'Ketik pesan...'}
          onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && void send()}
          enterKeyHint="send" aria-label="Ketik pesan" autoComplete="off"
        />
        <button type="button" className="cb-btn emoji" onClick={() => setEmoji((v) => !v)} disabled={closed} aria-label="Pilih emoji" aria-expanded={emoji}>
          <span aria-hidden>🙂</span>
        </button>
      </div>
    </div>
  );
}

import { useMemo, useState } from 'react';
import { api, ApiError } from '../api';
import { useMeta } from '../meta';
import { navigate } from '../router';
import { session } from '../session';
import { Btn, Page, Spinner, toast } from '../ui';

export function ProfileForm({ avatars, name, setName, avatar, setAvatar, max }: {
  avatars: string[]; name: string; setName: (v: string) => void; avatar: string; setAvatar: (v: string) => void; max: number;
}) {
  return (
    <div className="card">
      <label className="field">
        <span>Nama panggilan</span>
        <input value={name} maxLength={max} onChange={(e) => setName(e.target.value)} placeholder="Contoh: Andi" autoComplete="nickname" />
      </label>
      <div className="field">
        <span>Avatar</span>
        <div className="avatar-grid" role="radiogroup" aria-label="Pilih avatar">
          {avatars.map((a) => (
            <button key={a} type="button" role="radio" aria-checked={a === avatar} className={`av-opt${a === avatar ? ' on' : ''}`} onClick={() => setAvatar(a)}>{a}</button>
          ))}
        </div>
      </div>
    </div>
  );
}

export function useProfile(avatars: string[] | undefined) {
  const saved = session.profile();
  const [name, setName] = useState(saved.name);
  const [avatar, setAvatar] = useState(saved.avatar);
  const fallback = useMemo(() => avatars?.[Math.floor(Math.random() * avatars.length)] ?? '🐺', [avatars]);
  return { name, setName, avatar: avatar || fallback, setAvatar };
}

export function Start() {
  const { meta, error, retry } = useMeta();
  const prof = useProfile(meta?.avatars);
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);

  if (error) return <Page title="Mulai"><div className="card center"><p>{error}</p><Btn onClick={retry}>Coba lagi</Btn></div></Page>;
  if (!meta) return <Page title="Mulai"><Spinner /></Page>;

  const okName = prof.name.trim().length > 0;
  const create = async () => {
    if (!okName) return toast('Isi nama panggilanmu dulu.', 'error');
    setBusy(true);
    try {
      session.setProfile(prof.name.trim(), prof.avatar);
      const r = await api.create(prof.name.trim(), prof.avatar, session.clientId());
      session.setRoom(r.code, r.token, r.seat);
      navigate(`/room/${r.code}`);
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Gagal membuat ruang.', 'error');
    } finally {
      setBusy(false);
    }
  };
  const join = () => {
    const c = code.trim().toUpperCase().replace(/[^A-Z0-9]/g, '');
    if (c.length < 4) return toast('Masukkan kode ruang (5 karakter).', 'error');
    if (!okName) return toast('Isi nama panggilanmu dulu.', 'error');
    session.setProfile(prof.name.trim(), prof.avatar);
    navigate(`/join/${c}`);
  };

  return (
    <Page title="Mulai Bermain">
      <ProfileForm avatars={meta.avatars} max={meta.limits.name_max} {...prof} />
      <div className="card">
        <h2 className="h2">Buat ruang baru</h2>
        <p className="muted">Kamu jadi host: undang teman lewat tautan, isi sisa slot dengan bot, lalu mulai.</p>
        <Btn kind="primary" block busy={busy} onClick={create}>Buat Ruang</Btn>
      </div>
      <div className="card">
        <h2 className="h2">Punya kode ruang?</h2>
        <div className="row gap">
          <input className="code-input" value={code} maxLength={8} placeholder="KODE" aria-label="Kode ruang"
                 onChange={(e) => setCode(e.target.value.toUpperCase())} onKeyDown={(e) => e.key === 'Enter' && join()} />
          <Btn kind="gold" onClick={join}>Gabung</Btn>
        </div>
      </div>
    </Page>
  );
}

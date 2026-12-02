import { useEffect, useState } from 'react';
import { api, ApiError } from '../api';
import { useMeta } from '../meta';
import { navigate } from '../router';
import { session } from '../session';
import type { RoomView } from '../types';
import { Avatar, Btn, Page, Spinner, toast } from '../ui';
import { ProfileForm, useProfile } from './Start';

export function Join({ code }: { code: string }) {
  const { meta } = useMeta();
  const prof = useProfile(meta?.avatars);
  const [room, setRoom] = useState<RoomView | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const existing = session.room(code);

  useEffect(() => {
    let live = true;
    api.get(code, existing?.token ?? null, 0, 0)
      .then((r) => { if (live && !('unchanged' in r)) setRoom(r); })
      .catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [code, existing?.token]);

  useEffect(() => {
    if (room?.me.token_valid) navigate(`/room/${code}`, true); // sudah jadi anggota: langsung masuk
  }, [room, code]);

  if (err) return <Page title={`Ruang ${code}`}><div className="card center"><p>{err}</p><Btn onClick={() => navigate('/start')}>Kembali</Btn></div></Page>;
  if (!room || !meta) return <Page title={`Ruang ${code}`}><Spinner /></Page>;

  const filled = room.slots.filter((s) => s.kind !== 'empty').length;
  const humans = room.slots.filter((s) => s.kind === 'human');
  const closed = room.status !== 'lobby';

  const join = async () => {
    const name = prof.name.trim();
    if (!name) return toast('Isi nama panggilanmu dulu.', 'error');
    setBusy(true);
    try {
      session.setProfile(name, prof.avatar);
      const r = await api.join(code, name, prof.avatar, existing?.token, session.clientId());
      session.setRoom(r.code, r.token, r.seat);
      navigate(`/room/${r.code}`);
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'Gagal bergabung.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Page title={`Undangan Ruang ${code}`}>
      <div className="card">
        <p className="muted">Kamu diundang bermain Werewolf 11 pemain.</p>
        <div className="join-who">
          {humans.slice(0, 6).map((s) => (<span key={s.seat} className="chip"><Avatar emoji={s.avatar} seat={s.seat} size={22} /> {s.name}</span>))}
        </div>
        <p className="muted">Terisi {filled}/11 slot{closed ? ' · permainan sudah berjalan' : ''}.</p>
      </div>
      {closed ? (
        <div className="card center"><p>Permainan di ruang ini sedang berjalan. Kamu bisa bergabung lagi setelah ronde selesai.</p></div>
      ) : (
        <>
          <ProfileForm avatars={meta.avatars} max={meta.limits.name_max} {...prof} />
          <Btn kind="primary" block busy={busy} onClick={join}>Gabung ke Ruang</Btn>
        </>
      )}
    </Page>
  );
}

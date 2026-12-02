import { useEffect, useState } from 'react';
import { Game } from '../game/Game';
import { useMeta } from '../meta';
import { navigate } from '../router';
import { session } from '../session';
import { Btn, Page, Spinner, toast } from '../ui';
import { useRoom } from '../useRoom';
import { Lobby } from './Lobby';
import { Result } from './Result';

/** Rute /room/:code — memilih tampilan (lobi, permainan, hasil) dari status ruang yang diberikan server. */
export function RoomPage({ code }: { code: string }) {
  const sess = session.room(code);
  const { view, offline, gone, now, act } = useRoom(code, sess?.token ?? null);
  const { meta } = useMeta();
  const [, bump] = useState(0);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!sess) navigate(`/join/${code}`, true);
  }, [sess, code]);
  useEffect(() => {
    if (gone) session.forget(code);
  }, [gone, code]);

  if (!sess) return null;
  if (gone) {
    return <Page title={`Ruang ${code}`} back={null}><div className="card center"><p>Ruang ini sudah tidak ada (kedaluwarsa atau server dimulai ulang).</p><Btn onClick={() => navigate('/start')}>Buat / gabung ruang lain</Btn></div></Page>;
  }
  if (!view) return <Page title={`Ruang ${code}`} back={null}><Spinner text="Menyambung ke ruang…" /></Page>;
  if (!view.me.token_valid) {
    return (
      <Page title={`Ruang ${code}`} back={null}>
        <div className="card center">
          <p>Kamu tidak lagi terdaftar di ruang ini (dikeluarkan, atau sudah keluar).</p>
          <Btn onClick={() => { session.forget(code); navigate(`/join/${code}`); }}>Gabung lagi</Btn>
        </div>
      </Page>
    );
  }

  const result = view.status === 'finished' ? view.game?.result ?? null : view.last_result;
  const showResult = !!result && session.dismissed(code) < result.game_no;

  const leave = async () => {
    try { await act({ type: 'leave' }); } catch { /* sudah tidak terdaftar */ }
    session.forget(code);
    navigate('/');
  };
  const back = async () => {
    if (!result) return;
    setBusy(true);
    try {
      if (view.status === 'finished') await act({ type: 'back_to_lobby' });
      session.dismiss(code, result.game_no);
      bump((n) => n + 1);
    } catch (e) {
      toast((e as Error).message, 'error');
    } finally {
      setBusy(false);
    }
  };

  if (view.status === 'playing' && view.game) {
    return <Game view={view} act={act} now={now} code={code} offline={offline} maxChat={meta?.limits.chat_max ?? 200} />;
  }
  if (showResult && result) return <Result result={result} mySeat={view.me.seat} onBack={back} onLeave={leave} busy={busy} />;
  if (view.status === 'finished') {
    // hasil sudah ditutup tetapi ruang belum dikembalikan ke lobi: kembalikan sekarang.
    return <Page title="Ruang" back={null}><div className="card center"><p>Permainan selesai.</p><Btn busy={busy} onClick={back}>Kembali ke Lobi</Btn></div></Page>;
  }
  return <Lobby view={view} act={act} code={code} />;
}

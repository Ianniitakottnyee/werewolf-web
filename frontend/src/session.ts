/** Sesi pemain disimpan di localStorage (aman terhadap mode privat/akses diblokir). */
const KEY = 'werewolf_play_v1';

interface Store {
  name: string;
  avatar: string;
  last: string | null;
  rooms: Record<string, { token: string; seat: number }>;
  dismissed: Record<string, number>; // kode ruang -> game_no hasil yang sudah ditutup
}

const empty = (): Store => ({ name: '', avatar: '', last: null, rooms: {}, dismissed: {} });
let mem: Store | null = null;

function load(): Store {
  if (mem) return mem;
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) mem = { ...empty(), ...(JSON.parse(raw) as Partial<Store>) };
  } catch {
    /* abaikan */
  }
  return (mem ??= empty());
}

function save(): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(load()));
  } catch {
    /* abaikan: tetap jalan dari memori */
  }
}

export const session = {
  profile: () => ({ name: load().name, avatar: load().avatar }),
  setProfile(name: string, avatar: string) {
    Object.assign(load(), { name, avatar });
    save();
  },
  room: (code: string) => load().rooms[code.toUpperCase()] ?? null,
  setRoom(code: string, token: string, seat: number) {
    const s = load();
    s.rooms[code.toUpperCase()] = { token, seat };
    s.last = code.toUpperCase();
    save();
  },
  forget(code: string) {
    const s = load();
    delete s.rooms[code.toUpperCase()];
    if (s.last === code.toUpperCase()) s.last = null;
    save();
  },
  last: () => load().last,
  dismissed: (code: string) => load().dismissed[code.toUpperCase()] ?? 0,
  dismiss(code: string, gameNo: number) {
    load().dismissed[code.toUpperCase()] = gameNo;
    save();
  },
};

/**
 * KONTRAK API antara backend (backend/app/play) dan frontend.
 * Server bersifat otoritatif: seluruh aturan dihitung di server, UI hanya menampilkan
 * apa yang diterima dan mengirim kembali pilihan pemain lewat `POST /act`.
 * Semua waktu = epoch detik (float). Gunakan `server_time` untuk menghitung selisih jam.
 */
export type Faction = 'good' | 'evil' | 'neutral';

// ───────────────────────── GET /api/play/meta ─────────────────────────
export interface RoleSkill {
  name: string;
  kind: 'aktif' | 'pasif' | 'voting' | 'kemenangan';
  text: string;
}
export interface RoleCard {
  name: string;
  faction: Faction;
  faction_label: string;       // "Tim Baik" | "Tim Jahat" | "Netral"
  hp: number;                  // HP awal
  max_hp: number;
  votes: number;               // bobot vote
  tagline: string;             // satu kalimat ringkas
  skills: RoleSkill[];
  althea_buff: string;         // efek buff jika ditempeli Althea
  win_condition: string | null; // diisi untuk role netral
  notes: string[];
}
export interface RuleSection { title: string; intro?: string; bullets: string[] }
export interface RulesDoc {
  cycle: { title: string; text: string }[];   // siklus game, urut
  win_good: RuleSection;
  win_evil: RuleSection;
  neutral_note: string;                        // catatan: kondisi menang netral ada di tiap role
  damage: RuleSection;
  voting: RuleSection;
  tips: string[];
  composition?: string;                        // komposisi 11 pemain
  hp_note?: string;                            // alasan HP pemain lain disembunyikan
}
export interface Meta {
  roles: RoleCard[];
  rules: RulesDoc;
  avatars: string[];                           // emoji pilihan avatar
  limits: { players: number; name_max: number; chat_max: number };
  timer_presets: TimerPreset[];
  patch_notes: PatchNotes;                     // catatan perubahan (tab "Patch Notes" di Daftar Role)
}

// ───────────────────────── Patch notes (dalam /meta) ─────────────────────────
export type PatchKindKey = 'buff' | 'nerf' | 'adjust' | 'revamp';
export interface PatchKind { kind: PatchKindKey; symbol: string; label: string; color: string }
export interface PatchEntry {
  id: string;
  kind: PatchKindKey;
  at: string;                  // ISO 8601 (+07:00)
  roles: string[];             // role yang terdampak (boleh kosong untuk aturan umum)
  title: string;
  before: string;
  after: string;
}
export interface PatchNotes { version: string; kinds: PatchKind[]; entries: PatchEntry[] }

// ───────────────────────── GET /api/play/lore ─────────────────────────
export interface LoreItem { type: 'p' | 'bullet'; text: string }
export interface LoreChapter { title: string; label: string; items: LoreItem[] }
export interface LoreRelation { dir: string; target: string; rel: string; sentence: string; target_is_role: boolean }
export interface LoreMention { dir: string; from: string; rel: string; sentence: string }
export interface LoreRole {
  name: string;
  gender: string;
  faction: Faction;
  paragraphs: string[];
  relations: LoreRelation[];
  mentioned_by: LoreMention[];
}
export interface LoreDoc {
  story: LoreChapter[];
  relation_legend: string[];
  factions: { key: Faction; label: string; roles: string[] }[];
  roles: LoreRole[];
}

// ───────────────────────── GET /api/play/history ─────────────────────────
export interface HistoryRow {
  id: number;
  code: string;
  game_no: number;
  started_at: number | null;
  finished_at: number;         // epoch detik
  headline: string;
  winner_key: string;
  days: number;
  my_seat: number;
  my_name: string;
  my_role: string;
  my_result: 'win' | 'lose' | 'draw';
}
/** GET /api/play/history/{id}?client= — hasil lengkap (semua role + kronologi) milik pertandingan yang pernah diikuti. */
export type HistoryDetail = ResultView & { id: number; finished_at: number; my_seat: number };
export interface TimerPreset { key: 'cepat' | 'normal' | 'santai'; label: string; night: number; discussion: number; voting: number }

// ───────────────────────── Room / Lobby ─────────────────────────
export interface Slot {
  seat: number;                // 1..11
  kind: 'human' | 'bot' | 'empty';
  name: string | null;
  avatar: string | null;
  connected: boolean;
  is_host: boolean;
}
export interface RoomView {
  version: number;             // naik setiap ada perubahan state
  server_time: number;
  code: string;
  status: 'lobby' | 'playing' | 'finished';
  me: { seat: number | null; token_valid: boolean; is_host: boolean; name: string | null; avatar: string | null; card: string | null };
  host_seat: number | null;
  slots: Slot[];               // selalu 11 item
  settings: { timer_preset: 'cepat' | 'normal' | 'santai'; timers: { night: number; discussion: number; voting: number } };
  can_start: boolean;
  start_blockers: string[];    // alasan tombol mulai nonaktif
  game: GameView | null;       // null saat lobby
  last_result: ResultView | null; // hasil game terakhir (hanya untuk yang ikut main), tersedia sampai game berikutnya dimulai
}

// ───────────────────────── Game ─────────────────────────
export type Phase =
  | 'intro' | 'night' | 'morning' | 'discussion' | 'voting' | 'vote_review' | 'vote_result' | 'post_vote' | 'finished';

export interface PlayerView {
  seat: number;
  name: string;
  avatar: string;
  is_bot: boolean;
  is_me: boolean;
  alive: boolean;
  hp: number | null;           // HP hanya dikirim untuk diri sendiri (dan semua pemain saat game selesai); lainnya null
  role: string | null;         // diketahui saya: role sendiri, role terungkap (mati/Impostor), rekan tim jahat, hasil info
  role_faction: Faction | null;// faksi dari role di atas bila diketahui
  tags: string[];              // label kecil mis. "Tim Jahat", "Terungkap", "Dicurigai tim jahat"
  vote_count: number | null;   // jumlah suara diterima (hanya saat vote_review / vote_result)
  exposed: boolean;            // Impostor yang sudah membunuh: namanya tampil merah
}
export interface Chip { label: string; tone: 'info' | 'good' | 'warn' | 'bad' }
export interface MeView {
  seat: number;
  role: string;
  role_short: string;          // label singkat di kartu sendiri (mis. "Penjaga")
  faction: Faction;
  faction_label: string;
  alive: boolean;
  hp: number;
  max_hp: number;
  votes: number;               // bobot vote saat ini
  brief: string;               // ringkasan peran
  skills: { name: string; kind: string; text: string; uses_left: number | null }[];
  allies: { seat: number; role: string | null; label: string }[];
  notes: { id: number; text: string; kind: 'info' | 'warn' | 'result' }[]; // catatan privat (hasil penerawangan dst.)
  chips: Chip[];
}
export interface PromptOption { value: string; label: string; desc?: string; needs_target?: boolean; disabled?: boolean }
export interface PromptFlag { key: string; label: string; available: boolean }
/**
 * Prompt = satu keputusan yang bisa/harus diambil pemain sekarang. UI TIDAK perlu tahu aturan role:
 *  - kind 'pick'   : pilih min..max pemain dari `targets` (tap kartu pemain), lalu Konfirmasi / Lewati.
 *  - kind 'confirm': tombol Ya/Lewati (options kosong → pakai label "Gunakan"/"Lewati").
 *  - kind 'choice' : pilih satu `options` (jika option.needs_target → pilih juga target dari `targets`).
 *  - kind 'vote'   : seperti choice (vote/skip/abstain/store), plus `flags` (mis. vote tambahan Althea).
 * Kirim: POST act {type:'submit', prompt_id, option?, targets?, flags?:string[], skip?:boolean}.
 */
export interface Prompt {
  id: string;
  kind: 'pick' | 'confirm' | 'choice' | 'vote';
  group: 'night' | 'day' | 'vote' | 'post' | 'info';
  title: string;
  desc: string;
  targets: number[];
  min: number;
  max: number;
  options: PromptOption[];
  flags: PromptFlag[];
  required: boolean;           // true = harus diisi (mis. Impostor, sidang Hakim)
  tap?: boolean;               // true = pilih target dengan menekan foto pemain (peran pembunuh, Mata-mata, dst.)
  status: 'open' | 'submitted' | 'locked';
  chosen: { option: string | null; targets: number[]; flags: string[] } | null;
  result: string | null;       // hasil instan (mis. "Pemain 6 adalah Penjaga")
  deadline: number | null;
}
export interface ChatMsg {
  id: number; seat: number | null; name: string; avatar: string;
  channel: 'all' | 'evil' | 'dead' | 'system'; text: string; ts: number;
}
export interface LogEntry {
  id: number; day: number; phase: string; ts: number;
  kind: 'public' | 'private' | 'team' | 'system';
  text: string;
}
export interface VotingView {
  stage: 'voting' | 'review' | 'result';
  judge_candidates: number[] | null;   // sidang Hakim: hanya kandidat ini
  submitted_count: number;
  alive_count: number;
  my_submitted: boolean;
  skips: number | null;                // terlihat saat review/result
  abstains: number | null;
  votes: { voter: number; choice: string; target: number | null }[] | null; // review/result (bobot suara tidak dikirim)
  outcome: { eliminated: number | null; text: string } | null;                              // result
}
/** Tanda serangan di foto target — hanya dikirim ke Tim Jahat saat fase malam (mulai malam 2). */
export interface NightMark { from: number; to: number }
/** Log aksi pribadi (tab "Aksi" di menu ⚡). */
export interface ActionEntry { id: number; stage: string; kind: 'act' | 'passive' | 'vote' | string; text: string }
/** Kronologi lengkap (hanya setelah permainan selesai). */
export interface ChronicleEntry { id: number; stage: string; kind: 'act' | 'vote' | 'heal' | 'info' | 'death' | 'hit' | 'sys' | 'revive' | string; text: string; seats: number[] }
export interface ResultPlayer {
  seat: number; name: string; avatar: string; role: string; orig_role: string;
  faction: Faction; alive: boolean; won: boolean; hp: number;
}
export interface ResultView {
  game_no: number;             // nomor game di ruang ini (untuk menandai hasil yang sudah ditutup)
  winner_key: 'good' | 'evil' | 'penipu' | 'vampir' | 'cassel' | 'myth' | 'draw' | string;
  headline: string;            // "Tim Baik Menang!"
  reason: string;
  my_result: 'win' | 'lose' | 'draw';
  winning_seats: number[];
  players: ResultPlayer[];
  days: number;
  timeline: LogEntry[];        // log publik lengkap
  chronicle: ChronicleEntry[]; // kronologi detail per malam/hari (siapa melakukan apa pada siapa)
}
export interface GameView {
  day: number;
  night: number;
  phase: Phase;
  phase_label: string;         // "Aksi Di Malam Hari" dst., tampilkan apa adanya
  phase_ends_at: number | null;
  phase_total: number | null;
  status_text: string;         // panel biru di bawah bar tim, mis. "Silakan menunggu tindakan pemain yang lain"
  team_bar: { good: number; evil: number; neutral: number }; // komposisi tetap 6/3/2
  players: PlayerView[];       // 11 item urut seat
  me: MeView | null;           // null bila penonton
  prompts: Prompt[];
  chat_channels: ('all' | 'evil' | 'dead')[]; // kanal yang boleh dipakai mengirim pesan sekarang
  chat: ChatMsg[];
  log: LogEntry[];
  voting: VotingView | null;
  result: ResultView | null;
  night_marks: NightMark[];    // lihat NightMark
  actions: ActionEntry[];      // log aksi pribadi (maks. 250 terakhir)
}

// ───────────────────────── Request bodies ─────────────────────────
// POST /api/play/rooms                {name, avatar, client?}         → {code, token, seat}
// POST /api/play/rooms/{code}/join    {name, avatar, token?, client?} → {code, token, seat}
// GET  /api/play/lore                                              → LoreDoc
// GET  /api/play/history?client=&limit=                            → {matches: HistoryRow[]}
// GET  /api/play/history/{id}?client=                              → HistoryDetail
// GET  /api/play/rooms/{code}?token=&since=&wait=20             → RoomView | {unchanged:true, version}
// POST /api/play/rooms/{code}/act     ActBody                   → {ok:true, view:RoomView} | {ok:false, error:string}
export interface JoinResult { code: string; token: string; seat: number }
export type ActBody =
  | { token: string; type: 'bots_fill' | 'bots_clear' | 'start' | 'leave' | 'back_to_lobby' }
  | { token: string; type: 'kick'; seat: number }
  | { token: string; type: 'settings'; timer_preset: 'cepat' | 'normal' | 'santai' }
  | { token: string; type: 'rename'; name: string; avatar?: string }
  | { token: string; type: 'card'; role: string | null }              // kartu peran di lobi (null = lepas kartu)
  | { token: string; type: 'chat'; text: string; channel: 'all' | 'evil' | 'dead' }
  | { token: string; type: 'submit'; prompt_id: string; option?: string | null; targets?: number[]; flags?: string[]; skip?: boolean };

"""Core game state, phase transitions and deterministic night resolution.

Role-specific AI decisions are deliberately kept outside this module. The
engine only resolves actions submitted by agents, so the same rules can be
used for different AI profiles and reproducible balance experiments.
"""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal
import random
from .roles import ROLE_BY_NAME, ROLES

DamageType = Literal["physical", "magic", "true"]


def normalize_hp(value: float) -> float:
    """Round a health value to one decimal using conventional half-up rounding."""
    return float(Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
ActionKind = Literal[
    "information", "physical_damage", "magic_damage", "true_damage",
    "heal", "protect_physical", "reflect", "revive", "recruit",
    "redirect", "victim_sacrifice",
]


@dataclass
class PlayerState:
    player_id: int
    role_name: str
    faction: str
    hp: float
    max_hp: float
    votes: int
    alive: bool = True
    revealed: bool = False
    private_log: list[str] = field(default_factory=list)
    statuses: dict = field(default_factory=dict)

    def __post_init__(self):
        self.hp = normalize_hp(self.hp)
        self.max_hp = normalize_hp(self.max_hp)
        if self.hp < 0 or self.max_hp < 0 or self.hp > self.max_hp:
            raise ValueError("HP pemain harus berada di antara 0 dan HP maksimal.")


@dataclass
class GameState:
    seed: int
    day: int
    phase: str
    players: list[PlayerState]
    public_log: list[str] = field(default_factory=list)
    winner: str | None = None
    night_number: int = 1
    pending_actions: list["NightAction"] = field(default_factory=list)
    pending_votes: dict[int, int] = field(default_factory=dict)
    pending_vote_choices: dict[int, str] = field(default_factory=dict)
    pending_skips: int = 0
    pending_submissions: set[int] = field(default_factory=set)
    judge_candidates: set[int] | None = None
    woman_override_target: int | None = None
    woman_override_user_id: int | None = None
    penghasut_cancel_pending: bool = False
    last_vote_result: dict | None = None
    finished: bool = False

    def player(self, player_id: int) -> PlayerState:
        for player in self.players:
            if player.player_id == player_id:
                return player
        raise ValueError(f"Pemain {player_id} tidak ditemukan.")


@dataclass(frozen=True)
class NightAction:
    actor_id: int
    kind: ActionKind
    target_id: int | None = None
    value: float = 0.0
    information: str | None = None
    # redirect_to is a generic target-substitution hook for future effects;
    # Victim sacrifice is resolved separately and does not redirect damage.
    redirect_to: int | None = None


def create_game(role_names: list[str], seed: int | None = None) -> GameState:
    if len(role_names) != 11:
        raise ValueError("Satu permainan harus memiliki tepat 11 pemain.")
    if len(set(role_names)) != len(role_names):
        raise ValueError("Role tidak boleh duplikat dalam satu permainan.")
    counts = {"good": 0, "evil": 0, "neutral": 0}
    for name in role_names:
        if name not in ROLE_BY_NAME:
            raise ValueError(f"Role tidak dikenal: {name}")
        counts[ROLE_BY_NAME[name].faction] += 1
    if counts != {"good": 6, "evil": 3, "neutral": 2}:
        raise ValueError("Komposisi harus 6 tim baik, 3 tim jahat, dan 2 tim netral.")
    if "Penerawang" not in role_names or "Sorcerer" not in role_names:
        raise ValueError("Penerawang dan Sorcerer wajib ada dalam setiap permainan.")

    rng_seed = seed if seed is not None else random.SystemRandom().randint(0, 2**32 - 1)
    players = []
    for i, role_name in enumerate(role_names, start=1):
        role = ROLE_BY_NAME[role_name]
        max_hp = role.hp if role.max_hp is None else role.max_hp
        if role.hp > max_hp:
            raise ValueError(f"HP awal {role.name} melebihi batas maksimal HP.")
        player = PlayerState(i, role.name, role.faction, role.hp, max_hp, role.votes)
        if role.name == "Mata-mata":
            player.statuses["spy_disguised_to_evil"] = True
        players.append(player)
    return GameState(seed=rng_seed, day=1, phase="night", players=players)


def random_composition(seed: int | None = None) -> tuple[list[str], int]:
    """Draw 11 roles: 6 good, 3 evil, 2 neutral, without duplicates."""
    rng_seed = seed if seed is not None else random.SystemRandom().randint(0, 2**32 - 1)
    rng = random.Random(rng_seed)
    pools = {
        faction: [r.name for r in ROLES if r.faction == faction]
        for faction in ("good", "evil", "neutral")
    }
    good = ["Penerawang"] + rng.sample(
        [name for name in pools["good"] if name != "Penerawang"], 5
    )
    evil = ["Sorcerer"] + rng.sample(
        [name for name in pools["evil"] if name != "Sorcerer"], 2
    )
    neutral = rng.sample(pools["neutral"], 2)
    composition = good + evil + neutral
    rng.shuffle(composition)
    return composition, rng_seed


NEUTRAL_DISRUPTOR_ALWAYS = {"Vampir", "Myth", "Legend", "Cassel"}
NEUTRAL_ACTIVE_ALWAYS = {"Penipu"}
NEUTRAL_PASSIVE_ALWAYS = {"Survivor"}


def neutral_classification(player: PlayerState) -> str | None:
    """Return dynamic neutral class: disruptor, active, passive, or None."""
    if player.role_name in NEUTRAL_DISRUPTOR_ALWAYS:
        return "disruptor"
    if player.role_name in NEUTRAL_ACTIVE_ALWAYS:
        return "active"
    if player.role_name in NEUTRAL_PASSIVE_ALWAYS:
        return "passive"
    if player.role_name == "Trait":
        return "disruptor" if player.statuses.get("trait_kills", 0) > 0 else "active"
    if player.role_name == "Althea":
        return "passive" if player.statuses.get("althea_attached", False) else "disruptor"
    return None


def is_neutral_disruptor(player: PlayerState) -> bool:
    return neutral_classification(player) == "disruptor"


def is_neutral_active(player: PlayerState) -> bool:
    return neutral_classification(player) == "active"


def is_neutral_passive(player: PlayerState) -> bool:
    return neutral_classification(player) == "passive"


def count_alive_neutral_disruptors(game: GameState) -> int:
    return sum(1 for player in game.players if player.alive and is_neutral_disruptor(player))


def count_alive_neutral_active(game: GameState) -> int:
    return sum(1 for player in game.players if player.alive and is_neutral_active(player))


def evaluate_faction_win_conditions(game: GameState) -> dict[str, bool]:
    """Evaluate ordinary Good/Evil and Myth conditions; special wins have separate priority."""
    alive = [p for p in game.players if p.alive]
    evil_count = sum(1 for p in alive if p.faction == "evil") + sum(
        1 for p in alive if is_neutral_disruptor(p)
    )
    good_count = sum(1 for p in alive if p.faction == "good") + sum(
        1 for p in alive if is_neutral_active(p)
    )
    disruptors_alive = sum(1 for p in alive if is_neutral_disruptor(p))
    good_wins = evil_count == 0
    evil_wins = disruptors_alive == 0 and good_count <= sum(
        1 for p in alive if p.faction == "evil"
    )
    myth_alive = any(p.alive and p.role_name == "Myth" for p in game.players)
    myth_team_alive = sum(1 for p in alive if p.role_name in {"Myth", "Legend"})
    other_opponents_alive = any(
        p.alive and p.role_name not in {"Myth", "Legend"}
        and (p.faction in {"good", "evil"} or is_neutral_disruptor(p) or is_neutral_active(p))
        for p in game.players
    )
    myth_wins = myth_alive and myth_team_alive > 0 and not other_opponents_alive
    return {"good": good_wins, "evil": evil_wins, "myth": myth_wins}

def record_trait_kill(player: PlayerState) -> None:
    if player.role_name != "Trait":
        raise ValueError("Hanya Trait yang dapat mencatat kill Trait.")
    player.statuses["trait_kills"] = player.statuses.get("trait_kills", 0) + 1

def mark_althea_attached(player: PlayerState) -> None:
    if player.role_name != "Althea":
        raise ValueError("Status attachment ini hanya berlaku untuk Althea.")
    player.statuses["althea_attached"] = True


def attach_althea(game: GameState, althea_id: int, host_id: int) -> None:
    if game.finished or game.phase != "night":
        raise ValueError("Althea hanya dapat menempel pada fase malam.")
    althea = game.player(althea_id)
    host = game.player(host_id)
    if althea.role_name != "Althea" or not althea.alive:
        raise ValueError("Althea harus hidup untuk melakukan attachment.")
    if not host.alive or host_id == althea_id or host.role_name == "Althea":
        raise ValueError("Host tidak valid; Althea tidak dapat menempel pada Althea.")
    if althea.statuses.get("althea_attached", False):
        raise ValueError("Althea sudah menempel pada pemain lain.")
    althea.statuses.update({"althea_attached": True, "althea_host_id": host_id})
    althea.votes = 0
    host.statuses["althea_attached_by"] = althea_id
    host.statuses["althea_attached"] = True
    host.statuses["althea_vote_available"] = True
    host.statuses["althea_buff_role"] = host.role_name
    host.statuses["althea_buff_activated"] = False
    host.statuses["althea_buff_available"] = False


def activate_althea_buff(game: GameState, althea_id: int) -> None:
    althea = game.player(althea_id)
    if althea.role_name != "Althea" or not althea.alive or not althea.statuses.get("althea_attached"):
        raise ValueError("Althea harus hidup dan sudah menempel untuk mengaktifkan buff.")
    host_id = althea.statuses.get("althea_host_id")
    if host_id is None:
        raise ValueError("Data host Althea tidak ditemukan.")
    host = game.player(host_id)
    if not host.alive:
        raise ValueError("Host Althea sudah mati.")
    if host.statuses.get("althea_buff_activated"):
        raise ValueError("Buff skill Althea sudah diaktifkan.")
    host.statuses["althea_buff_activated"] = True
    host.statuses["althea_buff_available"] = True


def _kill_player_with_althea_cascade(game: GameState, player: PlayerState, cause: str) -> list[int]:
    """Kill a player and immediately kill any Althea attached to that host."""
    newly_dead: list[int] = []
    if player.role_name == "Althea":
        host_id = player.statuses.get("althea_host_id")
        if host_id is not None:
            host = game.player(host_id)
            host.statuses["althea_vote_available"] = False
            host.statuses["althea_buff_available"] = False
    if player.alive:
        player.alive = False
        player.hp = 0.0
        player.revealed = True
        newly_dead.append(player.player_id)
    for althea in game.players:
        if (althea.role_name == "Althea" and althea.alive
                and althea.statuses.get("althea_host_id") == player.player_id):
            althea.alive = False
            althea.hp = 0.0
            althea.revealed = True
            althea.statuses["death_cause"] = f"kematian host {player.player_id}"
            player.statuses["althea_vote_available"] = False
            player.statuses["althea_buff_available"] = False
            newly_dead.append(althea.player_id)
    return newly_dead


def submit_penghasut_damage(game: GameState, penghasut_id: int, target_id: int) -> float:
    """Spend all stored Penghasut physical damage on one target this night."""
    if game.finished or game.phase != "night":
        raise ValueError("Damage Penghasut hanya dapat digunakan pada fase malam.")
    actor = game.player(penghasut_id)
    if not actor.alive or actor.role_name != "Penghasut":
        raise ValueError("Hanya Penghasut yang masih hidup dapat menggunakan damage tersimpan.")
    if not _valid_target(game, target_id) or target_id == penghasut_id:
        raise ValueError("Target damage Penghasut tidak valid.")
    target = game.player(target_id)
    if actor.faction == "evil" and game.night_number >= 2 and target.faction == "evil":
        raise ValueError("Tim jahat tidak dapat menyerang sesama anggota mulai malam kedua.")
    damage = float(actor.statuses.get("penghasut_stored_damage", 0))
    if damage <= 0:
        raise ValueError("Penghasut tidak memiliki physical damage tersimpan.")
    actor.statuses["penghasut_stored_damage"] = 0.0
    game.pending_actions.append(NightAction(
        actor_id=penghasut_id, kind="physical_damage", target_id=target_id, value=damage
    ))
    return damage


def _valid_target(game: GameState, target_id: int | None) -> bool:
    if target_id is None:
        return False
    try:
        return game.player(target_id).alive
    except ValueError:
        return False


def submit_night_action(game: GameState, action: NightAction) -> None:
    if game.finished or game.phase != "night":
        raise ValueError("Aksi malam hanya dapat dikirim saat fase malam.")
    actor = game.player(action.actor_id)
    if not actor.alive:
        raise ValueError("Pemain yang sudah mati tidak dapat mengirim aksi malam.")
    if action.target_id is not None:
        try:
            target = game.player(action.target_id)
        except ValueError as exc:
            raise ValueError("Target aksi tidak ditemukan.") from exc
        if action.kind != "revive" and not target.alive:
            raise ValueError("Target aksi sudah mati.")
        if actor.faction == "evil" and action.kind in ("physical_damage", "magic_damage", "true_damage"):
            if game.night_number >= 2 and target.faction == "evil":
                raise ValueError("Tim jahat tidak dapat menyerang sesama anggota mulai malam kedua.")
    if action.kind not in ("information", "victim_sacrifice") and action.target_id is None:
        raise ValueError("Aksi ini membutuhkan target.")
    if action.kind == "victim_sacrifice" and actor.role_name != "Victim":
        raise ValueError("Hanya role Victim yang dapat mengorbankan diri.")
    if action.kind == "victim_sacrifice" and actor.statuses.get("victim_sacrifices_used", 0) >= 2:
        raise ValueError("Kesempatan pengorbanan Victim sudah habis.")
    if actor.role_name == "Vampir" and action.kind == "magic_damage":
        if normalize_hp(action.value) == 0.6:
            if not actor.statuses.get("althea_buff_available", False):
                raise ValueError("Damage Vampir 0.6 membutuhkan buff Althea yang sudah diaktifkan.")
        elif normalize_hp(action.value) != 0.3:
            raise ValueError("Damage Vampir harus 0.3 atau 0.6 dengan buff Althea.")
    if action.kind == "recruit":
        if actor.role_name != "Myth":
            raise ValueError("Hanya Myth yang dapat merekrut Legend.")
        if action.target_id == action.actor_id:
            raise ValueError("Myth tidak dapat merekrut dirinya sendiri.")
    if action.redirect_to is not None and not _valid_target(game, action.redirect_to):
        raise ValueError("Target pengganti tidak valid atau sudah mati.")
    if action.value < 0:
        raise ValueError("Nilai aksi tidak boleh negatif.")
    # Sorcerer's night-2+ divination is shared immediately with the evil team,
    # so later evil decisions in the same night can react to a revealed Spy.
    if (action.kind == "information" and action.information == "sorcerer_divination"
            and actor.role_name == "Sorcerer" and action.target_id is not None):
        target = game.player(action.target_id)
        result = f"Ramalan Sorcerer: pemain {target.player_id} adalah {target.role_name}."
        actor.private_log.append(result)
        if game.night_number >= 2:
            for teammate in game.players:
                if teammate.alive and teammate.faction == "evil":
                    teammate.private_log.append(result)
            if target.role_name == "Mata-mata":
                target.statuses["spy_revealed_to_evil"] = True
                game.public_log.append("Tim jahat berhasil mengungkap identitas Mata-mata.")
    if actor.role_name == "Mata-mata" and action.kind == "information" and action.target_id is not None:
        for evil_player in game.players:
            if evil_player.alive and evil_player.faction == "evil":
                evil_player.private_log.append(
                    f"Terlihat aksi menyerang dari pemain {actor.player_id} ke pemain {action.target_id}; "
                    "identitas pelaku dipersepsikan sebagai tim jahat."
                )
    game.pending_actions.append(action)


def _apply_information(game: GameState, action: NightAction) -> None:
    actor = game.player(action.actor_id)
    target = game.player(action.target_id) if action.target_id is not None else None
    if action.information == "sorcerer_divination" and actor.role_name == "Sorcerer" and target:
        message = f"Ramalan Sorcerer: pemain {target.player_id} adalah {target.role_name}."
        if message not in actor.private_log:
            actor.private_log.append(message)
        if game.night_number >= 2:
            for teammate in game.players:
                if teammate.alive and teammate.faction == "evil" and message not in teammate.private_log:
                    teammate.private_log.append(message)
            if target.role_name == "Mata-mata":
                target.statuses["spy_revealed_to_evil"] = True
        return
    message = action.information or (f"Informasi tentang pemain {target.player_id}." if target else "Informasi diterima.")
    actor.private_log.append(message)


def resolve_night(game: GameState) -> dict:
    """Resolve one night in the agreed global order.

    Information survives Dream Maker's dream-night cancellation. Physical
    protection is applied before simultaneous damage. Ordinary healing happens
    after damage/death checks; Vampir healing is the exception and resolves
    before incoming damage. Victim saves lethal targets at 0.1 HP. Thorn reflection follows damage, then
    death checks and Soulweaver-style revival; recruitment is last.
    """
    if game.finished or game.phase != "night":
        raise ValueError("Resolusi malam hanya dapat dilakukan pada fase malam.")

    # Normalize state at the resolver boundary as a safeguard against values
    # assigned by external callers: every HP value must use one decimal place.
    for player in game.players:
        player.hp = normalize_hp(player.hp)
        player.max_hp = normalize_hp(player.max_hp)

    actions = [a for a in game.pending_actions if game.player(a.actor_id).alive]
    dream_mode = any(
        game.player(a.actor_id).role_name == "Dream Maker" and a.kind == "redirect"
        and a.information == "dream"
        for a in actions
    )
    victim_actions = [a for a in actions if a.kind == "victim_sacrifice"]
    victim_id = victim_actions[0].actor_id if victim_actions and not dream_mode else None

    # 1. Information actions always resolve, including on dream nights.
    for action in actions:
        if action.kind == "information":
            _apply_information(game, action)

    blocked_spy_attacks = []
    for action in actions:
        if action.kind not in ("physical_damage", "magic_damage", "true_damage"):
            continue
        actor = game.player(action.actor_id)
        target = game.player(action.target_id) if action.target_id is not None else None
        if (actor.faction == "evil" and target is not None and target.role_name == "Mata-mata"
                and not target.statuses.get("spy_revealed_to_evil", False)):
            blocked_spy_attacks.append(action)
            actor.private_log.append("Serangan dibatalkan: Mata-mata belum terungkap oleh Sorcerer.")

    active = [a for a in actions if a.kind not in ("information", "victim_sacrifice") and a not in blocked_spy_attacks]
    if dream_mode:
        active = []
        game.public_log.append(f"Malam {game.night_number}: malam mimpi; aksi non-informasi dibatalkan.")

    # 2. Resolve explicit redirections (e.g. a Victim substitution) first.
    redirected: list[NightAction] = []
    for action in active:
        target_id = action.redirect_to or action.target_id
        redirected.append(NightAction(
            actor_id=action.actor_id, kind=action.kind, target_id=target_id,
            value=action.value, information=action.information,
            redirect_to=action.redirect_to,
        ))

    # 3. Physical shield: all physical damage to protected targets is blocked.
    protected = {
        a.target_id for a in redirected
        if a.kind == "protect_physical" and a.target_id is not None
    }

    # 4. Build the simultaneous damage batch. Victim identifies only players
    # who would die from this batch. Those players are left at exactly 0.1 HP;
    # their incoming attacks are canceled, not transferred to Victim. Victim
    # sacrifices itself even when nobody else would have died.
    damage_actions = [a for a in redirected if a.kind in ("physical_damage", "magic_damage", "true_damage")]
    preliminary: dict[int, float] = {}
    preliminary_true: set[int] = set()
    for action in damage_actions:
        target_id = action.target_id
        if target_id is None or not game.player(target_id).alive:
            continue
        if action.kind == "physical_damage" and target_id in protected:
            continue
        preliminary[target_id] = preliminary.get(target_id, 0.0) + action.value
        if action.kind == "true_damage" and action.value > 0:
            preliminary_true.add(target_id)

    saved_by_victim: set[int] = set()
    if victim_id is not None:
        saved_by_victim = {
            pid for pid, amount in preliminary.items()
            if pid != victim_id and (
                pid in preliminary_true
                or normalize_hp(game.player(pid).hp - amount) <= 0
            )
        }
        if saved_by_victim:
            game.public_log.append(
                "Victim mengorbankan diri dan menggantikan pemain yang seharusnya gugur: "
                + ", ".join(str(pid) for pid in sorted(saved_by_victim)) + "."
            )
        else:
            game.public_log.append("Victim mengorbankan diri meskipun tidak ada pemain lain yang akan gugur.")

    # Vampir heals before incoming damage, but Victim-canceled drain does not
    # count as damage actually inflicted and therefore grants no healing.
    vampir_preheals = [
        a for a in redirected
        if a.kind == "heal" and game.player(a.actor_id).role_name == "Vampir"
        and a.target_id is not None
    ]
    vampir_drains = [
        a for a in damage_actions
        if a.kind == "magic_damage" and game.player(a.actor_id).role_name == "Vampir"
        and a.target_id is not None
    ]
    successful_vampir_drains: set[int] = set()
    for action in vampir_preheals:
        target = game.player(action.target_id)
        if target.alive:
            target.hp = normalize_hp(min(target.max_hp, target.hp + action.value))
    for action in vampir_drains:
        target = game.player(action.target_id)
        vampir = game.player(action.actor_id)
        if normalize_hp(action.value) == 0.6:
            vampir.statuses["althea_buff_available"] = False
        if target.alive and vampir.alive and target.player_id not in saved_by_victim:
            actual_drain = min(action.value, target.hp)
            if actual_drain > 0:
                successful_vampir_drains.add(vampir.player_id)
                vampir.hp = normalize_hp(min(vampir.max_hp, vampir.hp + actual_drain))
    vampir_without_drain: list[int] = []
    vampir_actor_ids = successful_vampir_drains | {a.actor_id for a in vampir_preheals}
    for vampir in game.players:
        if vampir.alive and vampir.role_name == "Vampir" and vampir.player_id not in vampir_actor_ids:
            vampir.hp = normalize_hp(vampir.hp - 0.1)
            if vampir.hp <= 0:
                vampir_without_drain.append(vampir.player_id)

    damage_by_target: dict[int, float] = {}
    damage_sources: dict[int, list[tuple[int, float, str]]] = {}
    true_damage_targets: set[int] = set()
    for action in damage_actions:
        target_id = action.target_id
        if target_id is None or target_id in saved_by_victim:
            continue
        if not game.player(target_id).alive:
            continue
        if action.kind == "physical_damage" and target_id in protected:
            continue
        damage_by_target[target_id] = damage_by_target.get(target_id, 0.0) + action.value
        damage_sources.setdefault(target_id, []).append((action.actor_id, action.value, action.kind))
        if action.kind == "true_damage" and action.value > 0:
            true_damage_targets.add(target_id)

    # Saved players survive with a fixed 0.1 HP, regardless of their prior HP
    # or the amount/type of attacks that would otherwise have killed them.
    for player_id in saved_by_victim:
        saved_player = game.player(player_id)
        saved_player.hp = 0.1
        saved_player.private_log.append("Kamu terselamatkan oleh pengorbanan Victim dan tersisa 0,1 HP.")

    # Preserve each Thorn's HP immediately before the simultaneous damage
    # batch. If Thorn survives, each attacker receives its own dealt amount,
    # capped by that pre-hit HP. If Thorn dies, each attacker receives the
    # Thorn's full pre-hit HP (not a divided share).
    thorn_reflections: list[tuple[int, int, float]] = []
    thorn_pre_hit_hp: dict[int, float] = {}
    for target_id, amount in damage_by_target.items():
        target = game.player(target_id)
        if target.role_name == "Thorn" and amount > 0:
            thorn_pre_hit_hp[target_id] = target.hp
        target.hp = normalize_hp(target.hp - amount)

    # 5. Damage deaths happen before healing. Survivor's one-time immunity is
    # consumed only when it would otherwise die during a night resolution.
    death_causes: dict[int, list[str]] = {}
    for vampir_id in vampir_without_drain:
        vampir = game.player(vampir_id)
        vampir.alive = False
        vampir.hp = 0.0
        vampir.revealed = True
        death_causes.setdefault(vampir_id, []).append("kehilangan 0.1 HP karena tidak menghisap")
    if victim_id is not None:
        victim = game.player(victim_id)
        althea_id = victim.statuses.get("althea_attached_by")
        althea = game.player(althea_id) if althea_id is not None else None
        first_substituted_sacrifice = bool(
            althea and althea.alive and victim.statuses.get("althea_buff_activated")
            and victim.statuses.get("althea_buff_available")
            and victim.statuses.get("victim_sacrifices_used", 0) == 0
        )
        if first_substituted_sacrifice:
            victim.statuses["victim_sacrifice_substituted_this_night"] = True
            althea.alive = False
            althea.hp = 0.0
            althea.revealed = True
            althea.statuses["death_cause"] = "menggantikan pengorbanan Victim"
            death_causes.setdefault(althea.player_id, []).append("menggantikan pengorbanan Victim")
            victim.statuses["victim_sacrifices_used"] = 1
            victim.statuses["althea_buff_available"] = False
            victim.statuses["althea_vote_available"] = False
            game.public_log.append("Althea menggantikan pengorbanan pertama Victim; Victim tetap hidup.")
        else:
            victim.alive = False
            victim.hp = 0.0
            victim.revealed = True
            death_causes.setdefault(victim_id, []).append("pengorbanan Victim")
            victim.statuses["victim_sacrifices_used"] = victim.statuses.get("victim_sacrifices_used", 0) + 1
    for target_id, amount in damage_by_target.items():
        target = game.player(target_id)
        if (target_id == victim_id and not game.player(victim_id).statuses.get("victim_sacrifice_substituted_this_night", False)):
            continue
        if target_id not in true_damage_targets and target.hp > 0:
            continue
        if target.role_name == "Survivor" and not target.statuses.get("survivor_night_immunity_used", False):
            target.statuses["survivor_night_immunity_used"] = True
            target.hp = max(0.1, target.hp)
            target.private_log.append("Imunitas malam Survivor aktif dan mencegah kematian.")
            continue
        target.alive = False
        target.hp = 0.0
        target.revealed = True
        causes = [
            f"{kind} damage"
            for _actor_id, dealt, kind in damage_sources.get(target_id, [])
            if dealt > 0
        ]
        death_causes.setdefault(target_id, []).extend(causes or ["damage"])

    # 6. Healing is applied only to players who survived the damage batch.
    for action in redirected:
        if (action.kind == "heal" and action.target_id is not None
                and action not in vampir_preheals):
            target = game.player(action.target_id)
            if target.alive:
                target.hp = normalize_hp(min(target.max_hp, target.hp + action.value))

    # 7. Thorn reflects after the original damage. Reflections are resolved
    # together, so multiple attackers each receive their applicable amount.
    for thorn_id, pre_hit_hp in thorn_pre_hit_hp.items():
        thorn = game.player(thorn_id)
        thorn_died = not thorn.alive
        for actor_id, dealt, _kind in damage_sources[thorn_id]:
            if actor_id == thorn_id or dealt <= 0:
                continue
            reflected = pre_hit_hp if thorn_died else min(dealt, pre_hit_hp)
            if reflected > 0:
                thorn_reflections.append((thorn_id, actor_id, reflected))

    reflected_by_attacker: dict[int, float] = {}
    for _thorn_id, attacker_id, amount in thorn_reflections:
        reflected_by_attacker[attacker_id] = reflected_by_attacker.get(attacker_id, 0.0) + amount
    for attacker_id, amount in reflected_by_attacker.items():
        attacker = game.player(attacker_id)
        if attacker.alive:
            attacker.hp = normalize_hp(attacker.hp - amount)

    # 8. Check reflection deaths and preserve all causes in the public log.
    for attacker_id, amount in reflected_by_attacker.items():
        attacker = game.player(attacker_id)
        if attacker.alive and attacker.hp <= 0:
            if attacker.role_name == "Survivor" and not attacker.statuses.get("survivor_night_immunity_used", False):
                attacker.statuses["survivor_night_immunity_used"] = True
                attacker.hp = 0.1
                attacker.private_log.append("Imunitas malam Survivor aktif dan mencegah kematian.")
            else:
                attacker.alive = False
                attacker.hp = 0.0
                attacker.revealed = True
                death_causes.setdefault(attacker_id, []).append("pantulan Thorn")

    # A host's death immediately kills its attached Althea. This is processed
    # before revival, so reviving the host cannot restore Althea.
    for dead_id in list(death_causes):
        dead_player = game.player(dead_id)
        if not dead_player.alive:
            if dead_player.role_name == "Althea":
                host_id = dead_player.statuses.get("althea_host_id")
                if host_id is not None:
                    host = game.player(host_id)
                    host.statuses["althea_vote_available"] = False
                    host.statuses["althea_buff_available"] = False
            for althea_id in _kill_player_with_althea_cascade(game, dead_player, "kematian host"):
                if althea_id != dead_id:
                    death_causes.setdefault(althea_id, []).append(f"kematian host {dead_id}")

    for player_id, causes in death_causes.items():
        player = game.player(player_id)
        if not player.alive:
            cause_text = " dan ".join(dict.fromkeys(causes))
            game.public_log.append(
                f"Pemain {player_id} ({player.role_name}) gugur pada malam {game.night_number} akibat {cause_text}."
            )

    # 8. Revival happens after all night damage and death checks.
    for action in redirected:
        if action.kind == "revive" and action.target_id is not None:
            target = game.player(action.target_id)
            if not target.alive:
                target.alive = True
                target.hp = normalize_hp(min(target.max_hp, max(action.value, 0.1)))
                target.revealed = True
                game.public_log.append(f"Pemain {target.player_id} dihidupkan kembali.")

    # 9. Recruitment / attachment effects are deliberately last.
    for action in redirected:
        if action.kind == "recruit" and action.target_id is not None:
            target = game.player(action.target_id)
            if target.alive:
                previous_role = target.role_name
                # Legend's HP cap is frozen at the target's current HP at the
                # moment of conversion, rather than using a universal value.
                target.role_name = "Legend"
                target.faction = "neutral"
                target.votes = ROLE_BY_NAME["Legend"].votes
                target.max_hp = target.hp
                target.statuses["recruited"] = True
                target.statuses["recruited_by"] = action.actor_id
                target.statuses["converted_from_role"] = previous_role
                game.public_log.append(
                    f"Pemain {target.player_id} direkrut Myth dan berubah menjadi Legend."
                )

    # Reveal Impostor after the night following its post-vote attack: this is
    # the next morning, not the start of the night.
    for player in game.players:
        if player.statuses.pop("reveal_next_day", False):
            player.revealed = True

    # At the morning after night one, every living evil player learns all
    # evil teammates and their exact roles. Night-one Sorcerer visions remain private.
    if game.night_number == 1:
        evil_players = [p for p in game.players if p.faction == "evil"]
        for member in evil_players:
            member.statuses["evil_known_teammates"] = [
                {"player_id": other.player_id, "role": other.role_name}
                for other in evil_players if other.player_id != member.player_id
            ]
            member.private_log.append("Identitas dan role seluruh anggota tim jahat kini terungkap.")

    for player in game.players:
        player.statuses.pop("victim_sacrifice_substituted_this_night", None)
    game.pending_actions.clear()
    game.phase = "day"
    game.public_log.append(f"Hari {game.day} dimulai. {sum(p.alive for p in game.players)} pemain masih hidup.")
    return {
        "dream_mode": dream_mode,
        "damage": {str(k): round(v, 4) for k, v in damage_by_target.items()},
        "protected": sorted(protected),
        "blocked_spy_attacks": len(blocked_spy_attacks),
        "victim_id": victim_id,
        "saved_by_victim": sorted(saved_by_victim),
        "alive_count": sum(p.alive for p in game.players),
        "phase": game.phase,
    }


def activate_judge(game: GameState, judge_id: int, candidate_ids: list[int]) -> dict:
    """Hakim restarts the current vote with a mandatory restricted candidate set."""
    if game.finished or game.phase != "day":
        raise ValueError("Hakim hanya dapat mengaktifkan skill pada sesi voting.")
    judge = game.player(judge_id)
    if not judge.alive or judge.role_name != "Hakim":
        raise ValueError("Hanya Hakim yang masih hidup yang dapat menggunakan skill ini.")
    if judge.statuses.get("judge_used", False):
        raise ValueError("Skill Hakim sudah pernah digunakan.")
    if not 2 <= len(candidate_ids) <= 4 or len(set(candidate_ids)) != len(candidate_ids):
        raise ValueError("Hakim harus memilih 2 sampai 4 pemain berbeda.")
    for pid in candidate_ids:
        if not _valid_target(game, pid) or pid == judge_id:
            raise ValueError("Semua target Hakim harus pemain lain yang masih hidup.")
    expected_voters = {p.player_id for p in game.players if p.alive}
    if game.pending_submissions != expected_voters:
        raise ValueError("Hakim hanya dapat mengaktifkan sidang setelah semua pemain mengirim pilihan awal.")
    # Votes from the previous session are fully returned/reset. A stored
    # Penghasut choice has already converted to physical damage at submission.
    game.pending_votes.clear()
    game.pending_vote_choices.clear()
    game.pending_skips = 0
    game.pending_submissions.clear()
    game.judge_candidates = set(candidate_ids)
    game.woman_override_target = None  # canceled, but not consumed
    game.woman_override_user_id = None
    judge.statuses["judge_used"] = True
    return {"judge_id": judge_id, "candidates": sorted(candidate_ids), "votes_reset": True,
            "woman_override_canceled": True, "phase": game.phase}


def activate_woman_override(game: GameState, woman_id: int, target_id: int) -> None:
    if game.finished or game.phase != "day":
        raise ValueError("Override hanya dapat digunakan saat voting.")
    woman = game.player(woman_id)
    if not woman.alive or woman.role_name != "Warga Desa Wanita":
        raise ValueError("Hanya Warga Desa Wanita yang masih hidup dapat menggunakan override.")
    if woman.statuses.get("woman_override_used", False):
        raise ValueError("Skill override Warga Desa Wanita sudah digunakan.")
    if not _valid_target(game, target_id) or target_id == woman_id:
        raise ValueError("Target override tidak valid.")
    if game.judge_candidates is not None and target_id not in game.judge_candidates:
        raise ValueError("Target override harus termasuk daftar pilihan Hakim.")
    game.woman_override_target = target_id
    game.woman_override_user_id = woman_id


def activate_penghasut_cancel(game: GameState, penghasut_id: int) -> None:
    if game.finished or game.phase != "day":
        raise ValueError("Penghasut hanya dapat membatalkan voting saat sesi voting.")
    player = game.player(penghasut_id)
    if not player.alive or player.role_name != "Penghasut":
        raise ValueError("Hanya Penghasut yang masih hidup dapat membatalkan voting.")
    if player.statuses.get("penghasut_cancel_used", False):
        raise ValueError("Skill pembatalan Penghasut sudah digunakan.")
    player.statuses["penghasut_cancel_used"] = True
    game.penghasut_cancel_pending = True


def submit_vote(
    game: GameState, voter_id: int, target_id: int | None = None,
    choice: str = "vote", use_althea_vote: bool = False,
) -> None:
    """Submit vote, skip, abstention, or Penghasut's stored-vote choice."""
    if game.finished or game.phase != "day":
        raise ValueError("Voting hanya dapat dilakukan pada fase siang.")
    voter = game.player(voter_id)
    if not voter.alive:
        raise ValueError("Pemain mati tidak dapat memberikan suara.")
    if voter_id in game.pending_submissions:
        raise ValueError("Pemain sudah mengirim pilihan untuk sesi voting ini.")
    if choice not in {"vote", "skip", "abstain", "store"}:
        raise ValueError("Pilihan voting tidak dikenal.")
    if use_althea_vote and choice != "vote":
        raise ValueError("Vote tambahan Althea hanya dapat digunakan saat memilih target vote.")
    if choice == "store" and voter.role_name != "Penghasut":
        raise ValueError("Hanya Penghasut yang dapat menyimpan voting.")
    if game.judge_candidates is not None:
        if choice not in ({"vote", "abstain"} if voter.role_name == "Penghasut" else {"vote"}):
            raise ValueError("Dalam sidang Hakim, pilihan ini tidak diperbolehkan.")
    if choice == "vote":
        if not _valid_target(game, target_id):
            raise ValueError("Target voting tidak valid atau sudah mati.")
        if game.judge_candidates is not None and target_id not in game.judge_candidates:
            raise ValueError("Saat sidang Hakim, vote wajib diberikan kepada salah satu target yang dipilih.")
        game.pending_votes[voter_id] = target_id
        if use_althea_vote:
            if not voter.statuses.get("althea_vote_available", False):
                raise ValueError("Vote tambahan Althea tidak tersedia.")
            voter.statuses["althea_vote_available"] = False
            game.pending_vote_choices[voter_id] = "vote+althea"
        else:
            game.pending_vote_choices[voter_id] = "vote"
    elif choice == "skip":
        if game.judge_candidates is not None:
            raise ValueError("Skip tidak diperbolehkan dalam sidang Hakim.")
        game.pending_skips += 1
        game.pending_vote_choices[voter_id] = "skip"
    elif choice == "store":
        voter.statuses["penghasut_stored_damage"] = voter.statuses.get("penghasut_stored_damage", 0) + 1.0
        game.pending_vote_choices[voter_id] = "store"
    else:
        game.pending_vote_choices[voter_id] = "abstain"
    game.pending_submissions.add(voter_id)


def resolve_voting(game: GameState) -> dict:
    if game.finished or game.phase != "day":
        raise ValueError("Voting hanya dapat diselesaikan pada fase siang.")
    if game.penghasut_cancel_pending:
        game.pending_votes.clear()
        game.pending_vote_choices.clear()
        game.pending_skips = 0
        game.pending_submissions.clear()
        game.penghasut_cancel_pending = False
        game.judge_candidates = None
        game.woman_override_target = None
        game.woman_override_user_id = None
        game.last_vote_result = {"canceled": True, "reason": "Penghasut", "eliminated_id": None}
        game.phase = "post_voting"
        return game.last_vote_result

    expected_voters = {p.player_id for p in game.players if p.alive}
    if game.judge_candidates is not None and game.pending_submissions != expected_voters:
        raise ValueError("Dalam sidang Hakim, semua pemain hidup wajib mengirim pilihan.")

    totals: dict[int, int] = {}
    for voter_id, target_id in game.pending_votes.items():
        voter = game.player(voter_id)
        if voter.alive:
            weight = voter.votes
            if game.pending_vote_choices.get(voter_id) == "vote+althea":
                weight += 1
            totals[target_id] = totals.get(target_id, 0) + weight

    eliminated_id = game.woman_override_target
    tie = False
    skipped = False
    penipu_winner_id = None
    if eliminated_id is None and totals:
        highest = max(totals.values())
        if highest <= game.pending_skips:
            skipped = True
        else:
            leaders = sorted(pid for pid, count in totals.items() if count == highest)
            if len(leaders) == 1:
                eliminated_id = leaders[0]
            else:
                tie = True
                for pid in leaders:
                    candidate = game.player(pid)
                    if candidate.role_name == "Penipu" and candidate.statuses.get("althea_attached", False):
                        penipu_winner_id = pid
                        break

    if game.woman_override_target is not None and game.woman_override_user_id is not None:
        game.player(game.woman_override_user_id).statuses["woman_override_used"] = True
    if eliminated_id is not None:
        eliminated = game.player(eliminated_id)
        if eliminated.alive:
            for dead_id in _kill_player_with_althea_cascade(game, eliminated, "voting"):
                dead = game.player(dead_id)
                reason = "kematian host" if dead_id != eliminated_id else "voting"
                game.public_log.append(f"Pemain {dead_id} ({dead.role_name}) gugur melalui {reason}.")
    if penipu_winner_id is not None:
        game.finished = True
        game.winner = "Penipu"
        game.public_log.append("Penipu menang melalui hasil voting seri.")

    game.last_vote_result = {
        "totals": totals, "skips": game.pending_skips,
        "eliminated_id": eliminated_id, "tie": tie, "skipped": skipped,
        "penipu_winner_id": penipu_winner_id,
        "override_used": game.woman_override_target is not None,
    }
    game.pending_votes.clear()
    game.pending_vote_choices.clear()
    game.pending_skips = 0
    game.pending_submissions.clear()
    game.judge_candidates = None
    game.woman_override_target = None
    game.woman_override_user_id = None
    if not game.finished:
        game.phase = "post_voting"
    return game.last_vote_result

def resolve_post_voting(game: GameState, impostor_target_id: int | None = None) -> dict:
    """Impostor's guaranteed post-vote kill is resolved after voting."""
    if game.finished or game.phase != "post_voting":
        raise ValueError("Resolusi pasca-voting tidak berada pada fase yang benar.")
    impostors = [p for p in game.players if p.alive and p.role_name == "Impostor"]
    killed_id = None
    if impostors:
        if impostor_target_id is None:
            raise ValueError("Impostor yang masih hidup wajib memilih satu target setelah voting.")
        target = game.player(impostor_target_id)
        if not target.alive or target.player_id == impostors[0].player_id:
            raise ValueError("Target Impostor tidak valid.")
        if game.night_number >= 1 and target.faction == "evil":
            raise ValueError("Impostor tidak dapat menyerang teman tim jahat setelah identitas mereka terungkap.")
        if target.role_name == "Mata-mata" and not target.statuses.get("spy_revealed_to_evil", False):
            raise ValueError("Impostor belum dapat menyerang Mata-mata yang identitasnya belum terungkap.")
        killed_id = target.player_id
        dead_ids = _kill_player_with_althea_cascade(game, target, "Impostor")
        for dead_id in dead_ids:
            dead = game.player(dead_id)
            reason = "aksi Impostor" if dead_id == target.player_id else f"kematian host {target.player_id}"
            game.public_log.append(f"Pemain {dead_id} ({dead.role_name}) gugur akibat {reason}.")
        impostors[0].statuses["reveal_next_day"] = True
    game.phase = "night"
    game.night_number += 1
    game.day += 1
    game.last_vote_result = {**(game.last_vote_result or {}), "impostor_killed_id": killed_id}
    return game.last_vote_result


def public_state(game: GameState) -> dict:
    """Return only public-safe fields; never expose hidden roles by default."""
    return {
        "day": game.day,
        "night_number": game.night_number,
        "phase": game.phase,
        "alive_count": sum(p.alive for p in game.players),
        "players": [
            {
                "player_id": p.player_id,
                "alive": p.alive,
                "hp": normalize_hp(p.hp),
                "revealed_role": p.role_name if p.revealed else None,
            }
            for p in game.players
        ],
        "public_log": list(game.public_log),
        "winner": game.winner,
        "finished": game.finished,
        "pending_vote_submissions": len(game.pending_submissions),
    }


def private_state(game: GameState, viewer_id: int) -> dict:
    viewer = game.player(viewer_id)
    result = {"player_id": viewer_id, "role": viewer.role_name, "faction": viewer.faction,
              "alive": viewer.alive, "hp": viewer.hp, "private_log": list(viewer.private_log)}
    if viewer.statuses.get("althea_attached_by") is not None:
        result["althea_vote_available"] = bool(viewer.statuses.get("althea_vote_available", False))
        result["althea_buff_available"] = bool(viewer.statuses.get("althea_buff_available", False))
    if viewer.role_name == "Althea" and viewer.statuses.get("althea_attached"):
        result["host_id"] = viewer.statuses.get("althea_host_id")
    if viewer.role_name == "Penghasut":
        result["stored_physical_damage"] = viewer.statuses.get("penghasut_stored_damage", 0)
    if viewer.faction == "evil":
        result["known_teammates"] = list(viewer.statuses.get("evil_known_teammates", []))
        result["perceived_as_evil"] = [
            p.player_id for p in game.players
            if p.role_name == "Mata-mata" and p.alive
            and not p.statuses.get("spy_revealed_to_evil", False)
        ]
        result["revealed_spies"] = [
            p.player_id for p in game.players
            if p.role_name == "Mata-mata" and p.statuses.get("spy_revealed_to_evil", False)
        ]
    return result

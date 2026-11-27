import pytest
from pydantic import ValidationError
from app.engine import create_game, public_state, random_composition
from app.models import SimulationConfig
from app.roles import ROLES, ROLE_BY_NAME


def test_catalog_has_30_roles():
    assert len(ROLES) == 30


def test_random_composition_obeys_11_player_rules():
    roles, seed = random_composition(seed=7)
    assert len(roles) == 11
    assert len(set(roles)) == 11
    counts = {"good": 0, "evil": 0, "neutral": 0}
    for name in roles:
        counts[ROLE_BY_NAME[name].faction] += 1
    assert counts == {"good": 6, "evil": 3, "neutral": 2}
    assert "Penerawang" in roles
    assert "Sorcerer" in roles
    assert seed == 7


def test_seed_is_reproducible():
    roles_a, _ = random_composition(seed=123)
    roles_b, _ = random_composition(seed=123)
    assert roles_a == roles_b


def test_manual_composition_rejects_duplicates():
    roles, _ = random_composition(seed=19)
    good_roles = [name for name in roles if ROLE_BY_NAME[name].faction == "good"]
    duplicate = list(roles)
    good_indices = [i for i, name in enumerate(duplicate) if ROLE_BY_NAME[name].faction == "good"]
    duplicate[good_indices[-1]] = good_roles[0]
    with pytest.raises(ValidationError, match="duplikat"):
        SimulationConfig(roles=duplicate)


def test_valid_generated_composition_creates_game():
    roles, _ = random_composition(seed=1)
    game = create_game(roles, seed=1)
    assert len(game.players) == 11
    assert public_state(game)["alive_count"] == 11


def test_public_state_does_not_reveal_roles():
    roles, _ = random_composition(seed=2)
    game = create_game(roles, seed=2)
    state = public_state(game)
    assert all(p["revealed_role"] is None for p in state["players"])

from app.engine import (
    NightAction, resolve_night, resolve_post_voting, resolve_voting,
    submit_night_action, submit_vote,
)


def make_game_with(*required):
    rng_roles, _ = random_composition(seed=31)
    selected = []
    for faction, count in (("good", 6), ("evil", 3), ("neutral", 2)):
        fixed = [name for name in required if ROLE_BY_NAME[name].faction == faction]
        if faction == "good" and "Penerawang" not in fixed:
            fixed.append("Penerawang")
        if faction == "evil" and "Sorcerer" not in fixed:
            fixed.append("Sorcerer")
        pool = [r.name for r in ROLES if r.faction == faction and r.name not in fixed]
        selected.extend(fixed + [name for name in pool if name not in fixed][:count-len(fixed)])
    return create_game(selected, seed=31)


def test_night_damage_is_simultaneous_and_heal_does_not_rescue_zero_hp():
    game = make_game_with("Penerawang", "Sorcerer", "Dokter")
    target = next(p for p in game.players if p.role_name == "Dokter")
    submit_night_action(game, NightAction(actor_id=1, kind="true_damage", target_id=target.player_id, value=1.0))
    submit_night_action(game, NightAction(actor_id=2, kind="heal", target_id=target.player_id, value=1.0))
    resolve_night(game)
    assert target.alive is False
    assert target.hp <= 0


def test_physical_protection_blocks_physical_but_not_magic_damage():
    game = make_game_with("Penerawang", "Sorcerer", "Penjaga")
    guard = next(p for p in game.players if p.role_name == "Penjaga")
    target = next(p for p in game.players if p.player_id != guard.player_id)
    original = target.hp
    submit_night_action(game, NightAction(actor_id=guard.player_id, kind="protect_physical", target_id=target.player_id))
    submit_night_action(game, NightAction(actor_id=1, kind="physical_damage", target_id=target.player_id, value=0.5))
    submit_night_action(game, NightAction(actor_id=2, kind="magic_damage", target_id=target.player_id, value=0.2))
    resolve_night(game)
    assert target.hp == round(original - 0.2, 4)


def test_dream_maker_cancels_effects_but_information_remains():
    game = make_game_with("Penerawang", "Sorcerer", "Dream Maker")
    dreamer = next(p for p in game.players if p.role_name == "Dream Maker")
    target = next(p for p in game.players if p.player_id != dreamer.player_id)
    original = target.hp
    submit_night_action(game, NightAction(actor_id=dreamer.player_id, kind="redirect", target_id=target.player_id, information="dream"))
    submit_night_action(game, NightAction(actor_id=target.player_id, kind="information", target_id=dreamer.player_id, information="hasil pengamatan"))
    submit_night_action(game, NightAction(actor_id=1, kind="true_damage", target_id=target.player_id, value=0.5))
    resolve_night(game)
    assert target.hp == original
    assert "hasil pengamatan" in game.player(target.player_id).private_log


def test_voting_tie_does_not_eliminate_and_advances_to_post_voting():
    game = make_game_with("Penerawang", "Sorcerer")
    game.phase = "day"
    alive = [p for p in game.players if p.alive]
    submit_vote(game, alive[0].player_id, alive[1].player_id)
    submit_vote(game, alive[1].player_id, alive[0].player_id)
    result = resolve_voting(game)
    assert result["eliminated_id"] is None
    assert game.phase == "post_voting"


def test_impostor_action_resolves_after_vote():
    game = make_game_with("Penerawang", "Sorcerer", "Impostor")
    impostor = next(p for p in game.players if p.role_name == "Impostor")
    target = next(p for p in game.players if p.alive and p.player_id != impostor.player_id)
    # Enter post-voting through a no-vote resolution.
    resolve_voting(game) if game.phase == "day" else None
    # Start at day for this isolated post-vote test.
    game.phase = "post_voting"
    result = resolve_post_voting(game, target.player_id)
    assert result["impostor_killed_id"] == target.player_id
    assert not target.alive
    assert not impostor.revealed
    assert game.phase == "night"
    resolve_night(game)
    assert impostor.revealed


def test_revive_can_target_a_player_who_died_earlier_that_night():
    game = make_game_with("Penerawang", "Sorcerer", "Soulweaver")
    soulweaver = next(p for p in game.players if p.role_name == "Soulweaver")
    target = next(p for p in game.players if p.player_id != soulweaver.player_id)
    target.hp = 0
    target.alive = False
    submit_night_action(game, NightAction(actor_id=soulweaver.player_id, kind="revive", target_id=target.player_id, value=0.1))
    resolve_night(game)
    assert target.alive
    assert target.hp == 0.1


from app.engine import (
    count_alive_neutral_disruptors, is_neutral_disruptor,
    mark_althea_attached, record_trait_kill,
)

def test_neutral_disruptor_dynamic_classification():
    game = make_game_with("Penerawang", "Sorcerer", "Trait", "Penipu")
    by_role = {p.role_name: p for p in game.players}
    assert is_neutral_disruptor(by_role["Penipu"]) is False
    assert is_neutral_disruptor(by_role["Trait"]) is False
    record_trait_kill(by_role["Trait"])
    assert is_neutral_disruptor(by_role["Trait"]) is True

    game2 = make_game_with("Penerawang", "Sorcerer", "Althea", "Vampir")
    by_role2 = {p.role_name: p for p in game2.players}
    assert is_neutral_disruptor(by_role2["Vampir"]) is True
    assert is_neutral_disruptor(by_role2["Althea"]) is True
    mark_althea_attached(by_role2["Althea"])
    assert is_neutral_disruptor(by_role2["Althea"]) is False


def test_alive_neutral_disruptor_count_excludes_dead_players():
    game = make_game_with("Penerawang", "Sorcerer", "Trait", "Penipu")
    by_role = {p.role_name: p for p in game.players}
    record_trait_kill(by_role["Trait"])
    assert count_alive_neutral_disruptors(game) == 1
    by_role["Trait"].alive = False
    assert count_alive_neutral_disruptors(game) == 0

def test_trait_kill_counter_rejects_other_roles():
    game = make_game_with("Penerawang", "Sorcerer")
    player = game.players[0]
    with pytest.raises(ValueError, match="Hanya Trait"):
        record_trait_kill(player)

from app.engine import activate_judge, activate_woman_override, activate_penghasut_cancel


def _start_day(game):
    game.phase = "day"
    return [p for p in game.players if p.alive]


def test_judge_resets_all_votes_and_restricts_targets():
    game = make_game_with("Penerawang", "Sorcerer", "Hakim")
    players = _start_day(game)
    judge = next(p for p in players if p.role_name == "Hakim")
    candidates = [p.player_id for p in players if p.player_id != judge.player_id][:3]
    voter = next(p for p in players if p.player_id not in candidates and p.player_id != judge.player_id)
    for p in players:
        target = next(pid for pid in candidates if pid != p.player_id)
        submit_vote(game, p.player_id, target)
    result = activate_judge(game, judge.player_id, candidates)
    assert result["votes_reset"] is True
    assert game.pending_votes == {}
    with pytest.raises(ValueError, match="wajib diberikan"):
        submit_vote(game, voter.player_id, next(p.player_id for p in players if p.player_id not in candidates and p.player_id != voter.player_id))
    submit_vote(game, voter.player_id, candidates[1])
    assert game.pending_votes[voter.player_id] == candidates[1]


def test_judge_cancels_woman_override_without_consuming_it():
    game = make_game_with("Penerawang", "Sorcerer", "Hakim", "Warga Desa Wanita")
    players = _start_day(game)
    judge = next(p for p in players if p.role_name == "Hakim")
    woman = next(p for p in players if p.role_name == "Warga Desa Wanita")
    candidates = [p.player_id for p in players if p.player_id not in (judge.player_id, woman.player_id)][:3]
    for p in players:
        target = next(pid for pid in candidates if pid != p.player_id)
        submit_vote(game, p.player_id, target)
    activate_woman_override(game, woman.player_id, candidates[0])
    assert not woman.statuses.get("woman_override_used", False)
    activate_judge(game, judge.player_id, candidates)
    assert game.woman_override_target is None
    assert not woman.statuses.get("woman_override_used", False)
    activate_woman_override(game, woman.player_id, candidates[1])
    assert game.woman_override_target == candidates[1]


def test_penghasut_cancels_voting_and_consumes_skill():
    game = make_game_with("Penerawang", "Sorcerer", "Penghasut")
    players = _start_day(game)
    penghasut = next(p for p in players if p.role_name == "Penghasut")
    activate_penghasut_cancel(game, penghasut.player_id)
    result = resolve_voting(game)
    assert result["canceled"] is True
    assert penghasut.statuses["penghasut_cancel_used"] is True
    assert game.phase == "post_voting"
    game.phase = "day"
    with pytest.raises(ValueError, match="sudah digunakan"):
        activate_penghasut_cancel(game, penghasut.player_id)


def test_penipu_tie_win_only_when_althea_attached():
    game = make_game_with("Penerawang", "Sorcerer", "Penipu", "Althea")
    players = _start_day(game)
    penipu = next(p for p in players if p.role_name == "Penipu")
    althea = next(p for p in players if p.role_name == "Althea")
    penipu.statuses["althea_attached"] = True
    other = next(p for p in players if p.player_id not in (penipu.player_id, althea.player_id))
    # Make an exact tie between Penipu and another target.
    voters = [p for p in players if p.player_id not in (penipu.player_id, other.player_id)]
    submit_vote(game, voters[0].player_id, penipu.player_id)
    submit_vote(game, voters[1].player_id, other.player_id)
    result = resolve_voting(game)
    assert result["tie"] is True
    assert result["penipu_winner_id"] == penipu.player_id
    assert game.winner == "Penipu"
    assert game.finished


def test_true_damage_kills_regardless_of_remaining_hp():
    game = make_game_with("Penerawang", "Sorcerer")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    target.hp = 0.8
    submit_night_action(game, NightAction(actor_id=2, kind="true_damage", target_id=target.player_id, value=0.1))
    resolve_night(game)
    assert not target.alive


def test_survivor_one_time_night_immunity_blocks_true_damage():
    game = make_game_with("Penerawang", "Sorcerer", "Survivor")
    survivor = next(p for p in game.players if p.role_name == "Survivor")
    submit_night_action(game, NightAction(actor_id=2, kind="true_damage", target_id=survivor.player_id, value=0.1))
    resolve_night(game)
    assert survivor.alive
    assert survivor.hp == 0.1
    assert survivor.statuses["survivor_night_immunity_used"] is True


def test_thorn_reflects_dealt_damage_when_it_survives():
    game = make_game_with("Penerawang", "Sorcerer", "Thorn")
    thorn = next(p for p in game.players if p.role_name == "Thorn")
    attacker = next(p for p in game.players if p.player_id != thorn.player_id)
    attacker_hp = attacker.hp
    thorn_hp = thorn.hp
    submit_night_action(game, NightAction(actor_id=attacker.player_id, kind="magic_damage", target_id=thorn.player_id, value=0.2))
    resolve_night(game)
    assert thorn.alive
    assert thorn.hp == round(thorn_hp - 0.2, 4)
    assert attacker.hp == round(attacker_hp - 0.2, 4)


def test_dead_thorn_reflects_its_full_pre_hit_hp_to_each_attacker():
    game = make_game_with("Penerawang", "Sorcerer", "Thorn")
    thorn = next(p for p in game.players if p.role_name == "Thorn")
    attackers = [p for p in game.players if p.player_id != thorn.player_id][:2]
    thorn_hp_before_hit = thorn.hp
    attacker_hp_before_hit = {p.player_id: p.hp for p in attackers}
    for attacker in attackers:
        submit_night_action(game, NightAction(actor_id=attacker.player_id, kind="magic_damage", target_id=thorn.player_id, value=0.5))
    resolve_night(game)
    assert not thorn.alive
    for attacker in attackers:
        assert attacker.hp == round(attacker_hp_before_hit[attacker.player_id] - thorn_hp_before_hit, 4)


def test_victim_sacrifice_saves_every_player_who_would_die():
    game = make_game_with("Penerawang", "Sorcerer", "Victim", "Survivor")
    victim = next(p for p in game.players if p.role_name == "Victim")
    target_a = next(p for p in game.players if p.role_name == "Penerawang")
    target_b = next(p for p in game.players if p.role_name == "Survivor")
    target_a.hp = 0.2
    submit_night_action(game, NightAction(actor_id=victim.player_id, kind="victim_sacrifice"))
    submit_night_action(game, NightAction(actor_id=2, kind="true_damage", target_id=target_a.player_id, value=0.1))
    submit_night_action(game, NightAction(actor_id=3, kind="magic_damage", target_id=target_b.player_id, value=0.2))

    result = resolve_night(game)

    assert not victim.alive
    assert victim.revealed
    assert target_a.alive and target_a.hp == 0.1
    assert target_b.alive and target_b.hp == 0.1
    assert set(result["saved_by_victim"]) == {target_a.player_id, target_b.player_id}


def test_victim_dies_even_when_no_one_would_die():
    game = make_game_with("Penerawang", "Sorcerer", "Victim")
    victim = next(p for p in game.players if p.role_name == "Victim")
    target = next(p for p in game.players if p.player_id != victim.player_id)
    submit_night_action(game, NightAction(actor_id=victim.player_id, kind="victim_sacrifice"))
    submit_night_action(game, NightAction(actor_id=2, kind="magic_damage", target_id=target.player_id, value=0.1))

    result = resolve_night(game)

    assert not victim.alive
    assert target.alive and target.hp == round(target.max_hp - 0.1, 4)
    assert result["saved_by_victim"] == []


def test_victim_sacrifice_is_canceled_on_dream_night():
    game = make_game_with("Penerawang", "Sorcerer", "Victim", "Dream Maker")
    victim = next(p for p in game.players if p.role_name == "Victim")
    dreamer = next(p for p in game.players if p.role_name == "Dream Maker")
    target = next(p for p in game.players if p.player_id not in (victim.player_id, dreamer.player_id))
    submit_night_action(game, NightAction(actor_id=victim.player_id, kind="victim_sacrifice"))
    submit_night_action(game, NightAction(actor_id=dreamer.player_id, kind="redirect", target_id=target.player_id, information="dream"))
    submit_night_action(game, NightAction(actor_id=2, kind="true_damage", target_id=target.player_id, value=0.1))

    result = resolve_night(game)

    assert victim.alive
    assert target.alive
    assert result["victim_id"] is None


def test_non_victim_cannot_submit_victim_sacrifice():
    game = make_game_with("Penerawang", "Sorcerer")
    with pytest.raises(ValueError, match="Hanya role Victim"):
        submit_night_action(game, NightAction(actor_id=1, kind="victim_sacrifice"))


def test_victim_saves_lethal_targets_at_exactly_point_one_hp_without_transferring_damage():
    game = make_game_with("Penerawang", "Sorcerer", "Victim")
    victim = next(p for p in game.players if p.role_name == "Victim")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    target.hp = 0.25
    submit_night_action(game, NightAction(actor_id=victim.player_id, kind="victim_sacrifice"))
    submit_night_action(game, NightAction(actor_id=2, kind="magic_damage", target_id=target.player_id, value=0.8))
    result = resolve_night(game)
    assert not victim.alive
    assert target.alive
    assert target.hp == 0.1
    assert target.player_id in result["saved_by_victim"]
    assert result["damage"].get(str(victim.player_id), 0) == 0


def test_victim_does_not_save_players_who_survive_the_damage_batch():
    game = make_game_with("Penerawang", "Sorcerer", "Victim")
    victim = next(p for p in game.players if p.role_name == "Victim")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    submit_night_action(game, NightAction(actor_id=victim.player_id, kind="victim_sacrifice"))
    submit_night_action(game, NightAction(actor_id=2, kind="magic_damage", target_id=target.player_id, value=0.2))
    result = resolve_night(game)
    assert not victim.alive
    assert target.alive
    assert target.hp == 0.8
    assert result["saved_by_victim"] == []


def test_vampir_healing_resolves_before_incoming_damage():
    game = make_game_with("Penerawang", "Sorcerer", "Vampir")
    vampir = next(p for p in game.players if p.role_name == "Vampir")
    vampir.hp = 0.1
    vampir.max_hp = 0.5  # isolate ordering from the separate max-HP rule
    submit_night_action(game, NightAction(actor_id=vampir.player_id, kind="heal", target_id=vampir.player_id, value=0.3))
    submit_night_action(game, NightAction(actor_id=2, kind="magic_damage", target_id=vampir.player_id, value=0.2))
    resolve_night(game)
    assert vampir.alive
    assert vampir.hp == 0.2


def test_non_vampir_healing_still_happens_after_damage_and_cannot_rescue_dead_target():
    game = make_game_with("Penerawang", "Sorcerer", "Dokter")
    doctor = next(p for p in game.players if p.role_name == "Dokter")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    target.hp = 0.2
    submit_night_action(game, NightAction(actor_id=doctor.player_id, kind="heal", target_id=target.player_id, value=0.7))
    submit_night_action(game, NightAction(actor_id=2, kind="magic_damage", target_id=target.player_id, value=0.2))
    resolve_night(game)
    assert not target.alive
    assert target.hp == 0


def test_physical_shield_blocks_physical_but_not_magic_damage():
    game = make_game_with("Penerawang", "Sorcerer", "Penjaga")
    guardian = next(p for p in game.players if p.role_name == "Penjaga")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    attacker = next(p for p in game.players if p.player_id not in (guardian.player_id, target.player_id))
    submit_night_action(game, NightAction(actor_id=guardian.player_id, kind="protect_physical", target_id=target.player_id))
    submit_night_action(game, NightAction(actor_id=attacker.player_id, kind="physical_damage", target_id=target.player_id, value=0.4))
    submit_night_action(game, NightAction(actor_id=attacker.player_id, kind="magic_damage", target_id=target.player_id, value=0.2))
    resolve_night(game)
    assert target.alive
    assert target.hp == 0.8


def test_role_catalog_has_expected_max_hp_and_gender():
    expected = {
        "Warga Desa Pria": ("L", 1.5), "Warga Desa Wanita": ("P", 1.0),
        "Penjaga": ("L", 1.5), "Penerawang": ("P", 1.0),
        "Pemburu": ("L", 1.5), "Penyihir": ("P", 1.5),
        "Mata-mata": ("L", 1.0), "Dokter": ("P", 1.0),
        "Dream Maker": ("P", 1.0), "Soulweaver": ("P", 1.0),
        "Thorn": ("P", 2.0), "Hakim": ("L", 1.0),
        "Victim": ("L", 1.0), "Awakening": ("L", 1.5),
        "Werewolf": ("L", 1.5), "Sorcerer": ("P", 1.0),
        "Greed": ("L", 1.0), "Ghost": ("P", 1.0),
        "Impostor": ("L", 1.0), "Dukun": ("X", 1.0),
        "Penghasut": ("P", 1.0), "Bayangan": ("X", 0.5),
        "Vampir": ("L", 2.0), "Myth": ("P", 0.4),
        "Legend": ("-", None), "Althea": ("P", 0.1),
        "Cassel": ("X", 3.0), "Penipu": ("L", 1.0),
        "Survivor": ("L", 1.0), "Trait": ("L", 1.0),
    }
    assert len(ROLE_BY_NAME) == 30
    for name, (gender, max_hp) in expected.items():
        role = ROLE_BY_NAME[name]
        assert role.gender == gender
        assert role.max_hp == max_hp
        if max_hp is not None:
            assert role.hp <= max_hp, f"{name}: HP awal melebihi HP maksimal"


def test_create_game_uses_distinct_starting_and_max_hp():
    game = make_game_with("Penerawang", "Sorcerer", "Thorn", "Cassel")
    thorn = next(p for p in game.players if p.role_name == "Thorn")
    cassel = next(p for p in game.players if p.role_name == "Cassel")
    assert thorn.hp == 0.9
    assert thorn.max_hp == 2.0
    assert cassel.hp == 0.5
    assert cassel.max_hp == 3.0


def test_healing_is_capped_at_role_max_hp():
    game = make_game_with("Penerawang", "Sorcerer", "Thorn")
    thorn = next(p for p in game.players if p.role_name == "Thorn")
    thorn.hp = 1.9
    submit_night_action(game, NightAction(actor_id=thorn.player_id, kind="heal", target_id=thorn.player_id, value=1.0))
    resolve_night(game)
    assert thorn.hp == 2.0


def test_myth_conversion_sets_legend_max_hp_to_current_hp():
    game = make_game_with("Penerawang", "Sorcerer", "Myth")
    myth = next(p for p in game.players if p.role_name == "Myth")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    # Any externally assigned precision is normalized at the engine boundary.
    target.hp = 0.35
    submit_night_action(game, NightAction(actor_id=myth.player_id, kind="recruit", target_id=target.player_id))
    resolve_night(game)
    assert target.role_name == "Legend"
    assert target.faction == "neutral"
    assert target.hp == 0.4
    assert target.max_hp == 0.4
    assert target.votes == ROLE_BY_NAME["Legend"].votes


def test_all_role_starting_and_max_hp_use_one_decimal_place():
    from decimal import Decimal
    for role in ROLES:
        assert Decimal(str(role.hp)) == Decimal(str(role.hp)).quantize(Decimal("0.1"))
        if role.max_hp is not None:
            assert Decimal(str(role.max_hp)) == Decimal(str(role.max_hp)).quantize(Decimal("0.1"))


def test_hp_normalization_uses_nearest_tenth_half_up():
    from app.engine import normalize_hp
    assert normalize_hp(0.24) == 0.2
    assert normalize_hp(0.25) == 0.3
    assert normalize_hp(0.35) == 0.4


def test_damage_and_healing_keep_current_hp_to_one_decimal():
    game = make_game_with("Penerawang", "Sorcerer")
    attacker = next(p for p in game.players if p.role_name == "Sorcerer")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    submit_night_action(game, NightAction(actor_id=attacker.player_id, kind="magic_damage", target_id=target.player_id, value=0.25))
    resolve_night(game)
    assert target.hp == 0.8
    assert len(str(target.hp).split(".")[-1]) <= 1


def test_public_state_exposes_hp_with_one_decimal_place():
    game = make_game_with("Penerawang", "Sorcerer")
    player = next(p for p in game.players if p.role_name == "Penerawang")
    player.hp = 0.35
    state = public_state(game)
    exposed = next(p for p in state["players"] if p["player_id"] == player.player_id)
    assert exposed["hp"] == 0.4


def test_skill_catalog_covers_all_30_roles():
    from app.skill_catalog import ROLE_SKILLS, ALTHEA_BUFFS
    assert set(ROLE_SKILLS) == set(ROLE_BY_NAME)
    assert len(ROLE_SKILLS) == 30
    assert set(ALTHEA_BUFFS) - {"Umum"} == set(ROLE_BY_NAME) - {"Althea"}


def test_skill_catalog_records_latest_confirmed_role_details():
    from app.skill_catalog import ROLE_SKILLS, ALTHEA_BUFFS
    assert "0.8 physical" in ROLE_SKILLS["Werewolf"][0]["effect"]
    assert "0.3 physical" in ROLE_SKILLS["Greed"][0]["effect"]
    assert "0.2 setiap malam" in ROLE_SKILLS["Greed"][0]["effect"]
    assert "1 magic damage" in ROLE_SKILLS["Sorcerer"][0]["effect"]
    assert "setiap malam" in ROLE_SKILLS["Sorcerer"][1]["uses"]
    assert "0.3 magic" in ROLE_SKILLS["Vampir"][0]["effect"]
    assert "2 kali lipat" in ALTHEA_BUFFS["Thorn"]
    assert ROLE_SKILLS["Dream Maker"][0]["uses"] == 1


def test_skill_catalog_removes_questions_that_have_been_resolved():
    from app.skill_catalog import public_skill_catalog
    data = public_skill_catalog()
    topics = {item["topic"] for item in data["open_questions"]}
    assert "Penghasut" not in topics
    assert "Althea + Victim" not in topics
    assert "evil_team_information" in data["system_rules"]
    assert {item["topic"] for item in data["open_questions"]} == {
        "Vampir + Penjaga", "Sorcerer + Mata-mata pada malam pertama"
    }


def test_skill_catalog_api_payload_is_available():
    from app.skill_catalog import public_skill_catalog
    data = public_skill_catalog()
    assert len(data["roles"]) == 30
    assert "Vampir" in data["althea_buffs"]


def test_neutral_roles_are_classified_into_three_dynamic_groups():
    from app.engine import neutral_classification, is_neutral_active, is_neutral_passive
    game = make_game_with("Penerawang", "Sorcerer", "Penipu", "Trait")
    by_role = {p.role_name: p for p in game.players}
    assert neutral_classification(by_role["Penipu"]) == "active"
    assert is_neutral_active(by_role["Trait"])
    record_trait_kill(by_role["Trait"])
    assert neutral_classification(by_role["Trait"]) == "disruptor"

    game2 = make_game_with("Penerawang", "Sorcerer", "Althea", "Survivor")
    by_role2 = {p.role_name: p for p in game2.players}
    assert neutral_classification(by_role2["Althea"]) == "disruptor"
    mark_althea_attached(by_role2["Althea"])
    assert is_neutral_passive(by_role2["Althea"])
    assert is_neutral_passive(by_role2["Survivor"])


def test_good_and_evil_win_conditions_use_dynamic_neutral_groups():
    from app.engine import evaluate_faction_win_conditions
    game = make_game_with("Penerawang", "Sorcerer", "Penipu", "Trait")
    by_role = {p.role_name: p for p in game.players}
    # With evil still alive, Good cannot win; Penipu and Trait count as Good-side active.
    assert evaluate_faction_win_conditions(game)["good"] is False
    # Eliminate all evil and disruptors; Good-side active neutrals remain included.
    for p in game.players:
        if p.faction == "evil" or is_neutral_disruptor(p):
            p.alive = False
    result = evaluate_faction_win_conditions(game)
    assert result["good"] is True


# v0.14.0 rules added from the latest confirmed decisions.
def test_voting_skip_counts_but_abstention_does_not():
    from app.engine import submit_vote, resolve_voting
    game = make_game_with("Penerawang", "Sorcerer")
    game.phase = "day"
    alive = [p for p in game.players if p.alive]
    target = alive[-1]
    submit_vote(game, alive[0].player_id, target.player_id, choice="vote")
    submit_vote(game, alive[1].player_id, choice="skip")
    submit_vote(game, alive[2].player_id, choice="abstain")
    result = resolve_voting(game)
    assert result["skipped"] is True
    assert result["skips"] == 1
    assert result["eliminated_id"] is None


def test_voting_allows_self_vote():
    from app.engine import submit_vote, resolve_voting
    game = make_game_with("Penerawang", "Sorcerer")
    game.phase = "day"
    player = game.players[0]
    submit_vote(game, player.player_id, player.player_id)
    result = resolve_voting(game)
    assert result["totals"][player.player_id] == player.votes


def test_penghasut_stores_votes_as_damage_and_spends_all_on_one_target():
    from app.engine import submit_vote, submit_penghasut_damage
    game = make_game_with("Penerawang", "Sorcerer", "Penghasut")
    game.phase = "day"
    penghasut = next(p for p in game.players if p.role_name == "Penghasut")
    submit_vote(game, penghasut.player_id, choice="store")
    game.pending_submissions.clear()
    game.phase = "day"
    submit_vote(game, penghasut.player_id, choice="store")
    game.pending_submissions.clear()
    game.phase = "day"
    submit_vote(game, penghasut.player_id, choice="store")
    assert penghasut.statuses["penghasut_stored_damage"] == 3.0
    game.phase = "night"
    target = next(p for p in game.players if p.player_id != penghasut.player_id)
    target.hp = 0.5
    damage = submit_penghasut_damage(game, penghasut.player_id, target.player_id)
    assert damage == 3.0
    assert penghasut.statuses["penghasut_stored_damage"] == 0.0
    resolve_night(game)
    assert not target.alive
    assert target.hp == 0.0


def test_judge_allows_penghasut_only_vote_or_abstain():
    from app.engine import submit_vote, activate_judge
    game = make_game_with("Penerawang", "Sorcerer", "Hakim", "Penghasut")
    game.phase = "day"
    players = [p for p in game.players if p.alive]
    judge = next(p for p in players if p.role_name == "Hakim")
    penghasut = next(p for p in players if p.role_name == "Penghasut")
    candidates = [p.player_id for p in players if p.player_id != judge.player_id][:3]
    for player in players:
        if player.role_name == "Penghasut":
            submit_vote(game, player.player_id, choice="abstain")
        else:
            target_id = next(pid for pid in candidates if pid != player.player_id)
            submit_vote(game, player.player_id, target_id)
    activate_judge(game, judge.player_id, candidates)
    with pytest.raises(ValueError, match="tidak diperbolehkan"):
        submit_vote(game, penghasut.player_id, choice="store")
    submit_vote(game, penghasut.player_id, choice="abstain")


def test_althea_dies_with_host_even_if_host_is_revived():
    from app.engine import attach_althea, NightAction, submit_night_action, resolve_night
    game = make_game_with("Penerawang", "Sorcerer", "Althea")
    althea = next(p for p in game.players if p.role_name == "Althea")
    host = next(p for p in game.players if p.role_name == "Penerawang")
    attach_althea(game, althea.player_id, host.player_id)
    submit_night_action(game, NightAction(actor_id=2, kind="true_damage", target_id=host.player_id, value=1))
    submit_night_action(game, NightAction(actor_id=3, kind="revive", target_id=host.player_id, value=0.1))
    resolve_night(game)
    assert host.alive is True
    assert althea.alive is False
    assert host.statuses["althea_buff_available"] is False


def test_althea_replaces_victims_first_sacrifice_then_victim_can_sacrifice_again():
    from app.engine import attach_althea, activate_althea_buff, NightAction, submit_night_action, resolve_night
    game = make_game_with("Penerawang", "Sorcerer", "Victim", "Althea")
    victim = next(p for p in game.players if p.role_name == "Victim")
    althea = next(p for p in game.players if p.role_name == "Althea")
    target = next(p for p in game.players if p.player_id not in (victim.player_id, althea.player_id))
    attach_althea(game, althea.player_id, victim.player_id)
    activate_althea_buff(game, althea.player_id)
    target.hp = 0.1
    submit_night_action(game, NightAction(actor_id=victim.player_id, kind="victim_sacrifice"))
    submit_night_action(game, NightAction(actor_id=2, kind="true_damage", target_id=target.player_id, value=0.1))
    resolve_night(game)
    assert victim.alive is True
    assert althea.alive is False
    assert target.alive is True and target.hp == 0.1
    game.phase = "night"
    submit_night_action(game, NightAction(actor_id=victim.player_id, kind="victim_sacrifice"))
    resolve_night(game)
    assert victim.alive is False


def test_evil_team_reveals_teammates_after_night_one_but_not_sorcerer_vision():
    from app.engine import NightAction, submit_night_action, resolve_night, private_state
    game = make_game_with("Penerawang", "Sorcerer", "Werewolf", "Greed")
    sorcerer = next(p for p in game.players if p.role_name == "Sorcerer")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    other_evil = next(p for p in game.players if p.role_name == "Werewolf")
    submit_night_action(game, NightAction(actor_id=sorcerer.player_id, kind="information", target_id=target.player_id, information="sorcerer_divination"))
    resolve_night(game)
    sorcerer_state = private_state(game, sorcerer.player_id)
    other_state = private_state(game, other_evil.player_id)
    assert len(sorcerer_state["known_teammates"]) == 2
    assert len(other_state["known_teammates"]) == 2
    assert any("Penerawang" in msg for msg in sorcerer_state["private_log"])
    assert not any("Penerawang" in msg for msg in other_state["private_log"])


def test_sorcerer_reveals_spy_to_evil_immediately_on_night_two():
    from app.engine import NightAction, submit_night_action, resolve_night, private_state
    game = make_game_with("Penerawang", "Sorcerer", "Mata-mata", "Werewolf")
    sorcerer = next(p for p in game.players if p.role_name == "Sorcerer")
    spy = next(p for p in game.players if p.role_name == "Mata-mata")
    wolf = next(p for p in game.players if p.role_name == "Werewolf")
    resolve_night(game)  # end night one and reveal evil teammates
    game.phase = "night"
    game.night_number = 2
    # Queue the evil attack first: information is resolved before damage, so
    # Sorcerer's same-night reveal must still unlock the queued attack.
    submit_night_action(game, NightAction(actor_id=wolf.player_id, kind="physical_damage", target_id=spy.player_id, value=1.0))
    submit_night_action(game, NightAction(actor_id=sorcerer.player_id, kind="information", target_id=spy.player_id, information="sorcerer_divination"))
    assert spy.statuses["spy_revealed_to_evil"] is True
    assert spy.player_id in private_state(game, wolf.player_id)["revealed_spies"]
    resolve_night(game)
    assert not spy.alive


def test_vampir_althea_buff_heals_only_actual_drain():
    from app.engine import attach_althea, activate_althea_buff, NightAction, submit_night_action, resolve_night
    game = make_game_with("Penerawang", "Sorcerer", "Vampir", "Althea")
    vampir = next(p for p in game.players if p.role_name == "Vampir")
    althea = next(p for p in game.players if p.role_name == "Althea")
    target = next(p for p in game.players if p.player_id not in (vampir.player_id, althea.player_id))
    vampir.hp = 0.1
    target.hp = 0.5
    attach_althea(game, althea.player_id, vampir.player_id)
    activate_althea_buff(game, althea.player_id)
    submit_night_action(game, NightAction(actor_id=vampir.player_id, kind="magic_damage", target_id=target.player_id, value=0.6))
    resolve_night(game)
    assert vampir.hp == 0.6
    assert not target.alive


def test_evil_attack_on_undisclosed_spy_is_canceled_at_night_resolution():
    from app.engine import NightAction, submit_night_action, resolve_night
    game = make_game_with("Penerawang", "Sorcerer", "Mata-mata", "Werewolf")
    spy = next(p for p in game.players if p.role_name == "Mata-mata")
    wolf = next(p for p in game.players if p.role_name == "Werewolf")
    original_hp = spy.hp
    submit_night_action(game, NightAction(actor_id=wolf.player_id, kind="physical_damage", target_id=spy.player_id, value=1.0))
    result = resolve_night(game)
    assert spy.alive and spy.hp == original_hp
    assert result["blocked_spy_attacks"] == 1


def test_myth_must_eliminate_active_neutrals_but_not_passive_neutrals():
    from app.engine import evaluate_faction_win_conditions
    game = make_game_with("Penerawang", "Sorcerer", "Myth", "Penipu")
    myth = next(p for p in game.players if p.role_name == "Myth")
    penipu = next(p for p in game.players if p.role_name == "Penipu")
    for player in game.players:
        if player.player_id not in (myth.player_id, penipu.player_id):
            player.alive = False
    assert evaluate_faction_win_conditions(game)["myth"] is False
    penipu.alive = False
    assert evaluate_faction_win_conditions(game)["myth"] is True


def test_victim_canceled_vampir_drain_does_not_heal_vampir():
    from app.engine import NightAction, submit_night_action, resolve_night
    game = make_game_with("Penerawang", "Sorcerer", "Vampir", "Victim")
    vampir = next(p for p in game.players if p.role_name == "Vampir")
    victim = next(p for p in game.players if p.role_name == "Victim")
    target = next(p for p in game.players if p.role_name == "Penerawang")
    vampir.hp = 0.5
    target.hp = 0.2
    submit_night_action(game, NightAction(actor_id=vampir.player_id, kind="magic_damage", target_id=target.player_id, value=0.3))
    submit_night_action(game, NightAction(actor_id=victim.player_id, kind="victim_sacrifice"))
    result = resolve_night(game)
    assert target.alive and target.hp == 0.1
    assert vampir.hp == 0.4
    assert target.player_id in result["saved_by_victim"]


def test_vampir_loses_point_one_hp_when_it_does_not_drain():
    from app.engine import resolve_night
    game = make_game_with("Penerawang", "Sorcerer", "Vampir")
    vampir = next(p for p in game.players if p.role_name == "Vampir")
    original_hp = vampir.hp
    resolve_night(game)
    assert vampir.hp == round(original_hp - 0.1, 1)

"""Aturan fase malam mode bermain: urutan penyelesaian, damage, heal, Victim, Thorn, Soulweaver, dsb.

Semua HP dalam persepuluh (1,0 HP = 10). Rujukan: bagian 9 dan 10 Rangkuman Lengkap.
"""
import pytest

from app.play.abilities import night_slots, submit_night
from app.play.core import fl, t
from app.play.night import morning, preview_deaths, resolve_night
from app.roles import ROLE_BY_NAME
from play_helpers import make_match, night, pad


# ---------------------------------------------------------------- satuan HP
def test_hp_units_are_exact_tenths():
    assert t(0.1) == 1 and t(1.5) == 15 and t(0.7) == 7
    assert fl(15) == 1.5 and fl(t(0.3)) == 0.3
    assert sum(t(0.1) for _ in range(10)) == t(1.0)        # tidak ada galat floating point


# ---------------------------------------------------------------- damage dasar
def test_werewolf_claw_is_08_physical():
    m = make_match(pad(["Werewolf", "Penerawang"]))
    rep = night(m, (1, "claw", [2]))
    assert m.p(2).alive and m.p(2).hp == 2
    assert rep["died"] == {}


def test_damage_from_all_sources_is_summed_before_death_check():
    m = make_match(pad(["Werewolf", "Penerawang", "Sorcerer"]))
    rep = night(m, (1, "claw", [2]), (3, "sorc_attack", [2]))
    assert not m.p(2).alive and m.p(2).hp == 0
    assert set(rep["died"][2]) == {"phys", "magic"}                        # semua penyebab dicatat (9.2)


def test_penjaga_blocks_physical_but_not_magic():
    m = make_match(pad(["Werewolf", "Penerawang", "Penjaga"]))
    night(m, (1, "claw", [2]), (3, "protect", [2]))
    assert m.p(2).hp == 10
    m = make_match(pad(["Sorcerer", "Penerawang", "Penjaga"]))
    night(m, (1, "sorc_attack", [2]), (3, "protect", [2]))
    assert not m.p(2).alive


def test_penjaga_cannot_stop_vampir_drain_and_vampir_still_heals():
    m = make_match(pad(["Vampir", "Penerawang", "Penjaga"]))
    night(m, (1, "drain", [2]), (3, "protect", [2]))              # 10.4
    assert m.p(2).hp == 7 and m.p(1).hp == 4


def test_greed_damage_grows_each_night():
    m = make_match(pad(["Greed", "Penerawang"]))
    night(m, (1, "greed_attack", [2]))
    assert m.p(2).hp == 7                                          # malam 1: 0,3
    m.night_no = 2
    night(m, (1, "greed_attack", [2]))
    assert m.p(2).hp == 2                                          # malam 2: 0,5


def test_dukun_curse_starts_ticking_the_next_night():
    m = make_match(pad(["Dukun", "Penerawang"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    assert m.p(2).hp == 6 and 2 in m.curses                        # 0,4 magic pada malam pemasangan
    m.night_no = 2
    night(m)
    assert m.p(2).hp == 4                                          # kutukan -0,2 dari malam berikutnya


def test_penghasut_release_is_physical_and_blockable():
    m = make_match(pad(["Penghasut", "Penerawang", "Penjaga"]))
    m.p(1).st["stored"] = 2
    night(m, (1, "release", [2]), (3, "protect", [2]))
    assert m.p(2).alive and m.p(1).st["stored"] == 0
    m = make_match(pad(["Penghasut", "Penerawang"]))
    m.p(1).st["stored"] = 2
    rep = night(m, (1, "release", [2]))
    assert not m.p(2).alive and "phys" in rep["died"][2]


# ---------------------------------------------------------------- heal, racun, obat
def test_heal_comes_after_damage_and_cannot_save_the_dead():
    m = make_match(pad(["Werewolf", "Penerawang", "Dokter", "Sorcerer"]))
    night(m, (1, "claw", [2]), (3, "heal", [2]))
    assert 2 + 2 <= m.p(2).hp <= 2 + 7                             # 0,2 + acak 0,2–0,7
    m = make_match(pad(["Werewolf", "Penerawang", "Dokter", "Sorcerer"]))
    night(m, (1, "claw", [2]), (4, "sorc_attack", [2]), (3, "heal", [2]))
    assert not m.p(2).alive


def test_heal_is_deterministic_per_seed_and_night():
    a = make_match(pad(["Werewolf", "Penerawang", "Dokter"]), seed=5)
    b = make_match(pad(["Werewolf", "Penerawang", "Dokter"]), seed=5)
    night(a, (1, "claw", [2]), (3, "heal", [2]))
    night(b, (1, "claw", [2]), (3, "heal", [2]))
    assert a.p(2).hp == b.p(2).hp


def test_dokter_minimum_heal_grows_only_when_it_did_not_heal():
    m = make_match(pad(["Dokter"]))
    night(m)
    assert m.p(1).st["heal_min"] == 3
    night(m)
    assert m.p(1).st["heal_min"] == 4
    night(m, (1, "heal", [1]))
    assert m.p(1).st["heal_min"] == 4
    m.p(1).st["heal_min"] = 7
    night(m)
    assert m.p(1).st["heal_min"] == 7                              # batas atas 0,7


def test_poison_deals_2_magic_damage():
    m = make_match(pad(["Penyihir", "Penerawang"]))
    m.p(1).st["potions"] = {"poison": 1, "cure": 0}
    rep = night(m, (1, "poison_use", [2]))
    assert not m.p(2).alive and rep["died"][2] == ["poison"]
    assert m.p(1).st["potions"] == {"poison": 0, "cure": 0}


def test_potions_brewed_tonight_are_only_usable_from_the_next_night():
    m = make_match(pad(["Penyihir", "Penerawang"]))
    night(m, (1, "potion_make", [], "poison"))
    assert m.p(1).st["potions"] == {"poison": 0, "cure": 0} and m.p(1).st["brew"] == {"poison": 1, "cure": 0}
    with pytest.raises(ValueError):                                  # malam yang sama: belum ada stok
        submit_night(m, m.p(1), "poison_use", {"targets": [2]})
    morning(m)                                                       # pagi: ramuan selesai diracik
    assert m.p(1).st["potions"] == {"poison": 1, "cure": 0} and m.p(1).st["brew"] == {"poison": 0, "cure": 0}
    assert any("Ramuan selesai diracik" in n["text"] for n in m.notes[1])
    m.night_no = 2
    rep = night(m, (1, "poison_use", [2]))
    assert not m.p(2).alive and rep["died"][2] == ["poison"]


def test_poison_and_cure_on_same_target_cancel_each_other():
    m = make_match(pad(["Penyihir", "Penerawang"]))
    m.p(1).st["potions"] = {"poison": 1, "cure": 1}
    night(m, (1, "poison_use", [2]), (1, "cure_use", [2]))
    assert m.p(2).alive and m.p(2).hp == 10


def test_cure_restores_1_hp_capped_by_max_hp():
    m = make_match(pad(["Penyihir", "Penerawang", "Werewolf"]))
    m.p(1).st["potions"] = {"poison": 0, "cure": 1}
    night(m, (3, "claw", [2]), (1, "cure_use", [2]))
    assert m.p(2).hp == 10


# ---------------------------------------------------------------- Victim
def test_victim_saves_everyone_who_would_die_and_dies():
    m = make_match(pad(["Werewolf", "Penerawang", "Victim", "Sorcerer"]))
    rep = night(m, (1, "claw", [2]), (4, "sorc_attack", [2]), (3, "sacrifice"))
    assert m.p(2).alive and m.p(2).hp == 1                         # diselamatkan dengan HP 0,1
    assert not m.p(3).alive and rep["died"][3] == ["victim"]
    assert rep["saved"] == [2]


def test_victim_also_saves_from_true_damage_and_evil_targets():
    m = make_match(pad(["Pemburu", "Werewolf", "Victim"]))
    night(m, (1, "shoot", [2]), (3, "sacrifice"))
    assert m.p(2).alive and m.p(2).hp == 1 and m.p(1).alive


def test_victim_dies_even_if_nobody_was_going_to_die():
    m = make_match(pad(["Victim", "Penerawang"]))
    rep = night(m, (1, "sacrifice"))
    assert not m.p(1).alive and rep["saved"] == []                 # 4.9


def test_victim_does_not_touch_non_lethal_damage():
    m = make_match(pad(["Werewolf", "Penerawang", "Victim"]))
    night(m, (1, "claw", [2]), (3, "sacrifice"))
    assert m.p(2).hp == 2                                          # tidak akan mati -> damage tetap masuk


def test_althea_replaces_first_victim_sacrifice_then_victim_can_sacrifice_again():
    from app.play.abilities import althea_attach
    m = make_match(pad(["Werewolf", "Penerawang", "Victim", "Althea", "Sorcerer"]))
    althea_attach(m, m.p(4), m.p(3))
    m.p(3).st["althea"]["armed"] = True
    rep = night(m, (1, "claw", [2]), (5, "sorc_attack", [2]), (3, "sacrifice"))
    assert m.p(2).alive and m.p(2).hp == 1
    assert m.p(3).alive and not m.p(4).alive                       # 10.1: Althea mati, Victim tetap hidup
    assert rep["died"][4] == ["victim"]
    assert m.p(3).st["uses"]["sacrifice"] == 1                     # masih punya satu pengorbanan
    m.night_no = 2
    night(m, (1, "claw", [3]), (5, "sorc_attack", [3]), (3, "sacrifice"))
    assert not m.p(3).alive                                        # pengorbanan kedua: Victim kini mati sungguhan


# ---------------------------------------------------------------- Thorn
def test_thorn_reflects_the_damage_it_received_when_it_survives():
    m = make_match(pad(["Werewolf", "Thorn"]))
    night(m, (1, "claw", [2]))
    assert m.p(2).alive and m.p(2).hp == 1                         # 0,9 - 0,8
    assert m.p(1).hp == 2                                          # pantulan 0,8 (dibatasi HP Thorn 0,9)


def test_thorn_death_reflects_its_full_prior_hp_to_each_attacker():
    m = make_match(pad(["Werewolf", "Thorn", "Sorcerer"]))
    rep = night(m, (1, "claw", [2]), (3, "sorc_attack", [2]))
    assert not m.p(2).alive
    assert m.p(1).alive and m.p(1).hp == 1                         # 1,0 - 0,9
    assert not m.p(3).alive and "thorn" in rep["died"][3]          # 0,2 - 0,9


def test_thorn_with_althea_buff_doubles_reflection():
    m = make_match(pad(["Werewolf", "Thorn"]))
    m.p(2).st["thorn_x2"] = True
    rep = night(m, (1, "claw", [2]))
    assert not m.p(1).alive and "thorn" in rep["died"][1]          # 2 x 0,8 = 1,6 > 1,0


# ---------------------------------------------------------------- Pemburu, Trait, Bayangan
def test_pemburu_target_evil_or_neutral_dies_hunter_survives():
    for victim_role in ("Werewolf", "Penipu"):
        m = make_match(pad(["Pemburu", victim_role]))
        night(m, (1, "shoot", [2]))
        assert not m.p(2).alive and m.p(1).alive


def test_pemburu_hitting_a_good_player_dies_too():
    m = make_match(pad(["Pemburu", "Penerawang"]))
    rep = night(m, (1, "shoot", [2]))
    assert not m.p(2).alive and not m.p(1).alive
    assert "hunter" in rep["died"][1]


def test_pemburu_shot_ignores_penjaga_because_it_is_true_damage():
    m = make_match(pad(["Pemburu", "Werewolf", "Penjaga"]))
    night(m, (1, "shoot", [2]), (3, "protect", [2]))
    assert not m.p(2).alive


def test_trait_true_damage_kills_and_reveals_trait():
    m = make_match(pad(["Trait", "Penjaga"]))                     # HP 1,5 pun mati oleh true damage
    night(m, (1, "trait_kill", [2]))
    assert not m.p(2).alive
    assert m.p(1).st["kills"] == 1 and m.p(1).revealed and m.p(1).st["uses"]["kill"] == 0
    assert m.nclass(m.p(1)) == "disruptor"
    assert not any(s["id"] == "trait_kill" for s in night_slots(m, m.p(1)))     # sekali seumur game


def test_bayangan_attach_then_transfer_kills_host_and_hides_its_own_role():
    m = make_match(pad(["Bayangan", "Penerawang"]))
    night(m, (1, "shadow_attach", [2]))
    assert not any(s["id"] == "shadow_transfer" for s in night_slots(m, m.p(1)))    # belum boleh pindah di malam yang sama
    m.night_no = 2
    night(m, (1, "shadow_transfer"))
    assert not m.p(2).alive and not m.p(1).alive
    assert m.p(1).revealed and m.p(1).st["cover_role"] == "Penerawang"       # tampil publik sebagai role tubuh yang diambil alih
    assert "mati tercabik" in m.death_line(1) and "Rolenya: Penerawang" in m.death_line(1)


def test_bayangan_dies_with_host_if_host_dies_before_transfer():
    m = make_match(pad(["Bayangan", "Penerawang", "Werewolf", "Sorcerer"]))
    night(m, (1, "shadow_attach", [2]))
    m.night_no = 2
    night(m, (3, "claw", [2]), (4, "sorc_attack", [2]))
    assert not m.p(2).alive and not m.p(1).alive


# ---------------------------------------------------------------- Dream Maker, Soulweaver
def test_dream_night_cancels_damage_but_keeps_information():
    m = make_match(pad(["Dream Maker", "Werewolf", "Penerawang"]))
    rep = night(m, (1, "dream"), (2, "claw", [3]), (3, "divine", [2]))
    assert rep["dream"] and m.p(3).hp == 10
    assert m.p(1).st["uses"]["dream"] == 0
    assert m.knowledge[3][2] == "Werewolf"                          # informasi tetap berlaku


def test_dream_night_stops_curse_and_cassel():
    m = make_match(pad(["Dream Maker", "Dukun", "Penerawang", "Cassel"]))
    m.curses[3] = {"by": 2, "amt": 2, "since": 0}
    night(m, (1, "dream"))
    assert m.p(3).hp == 10 and m.p(4).hp == 5


def test_soulweaver_revives_with_01_hp_and_spends_the_use():
    m = make_match(pad(["Soulweaver", "Penerawang"]))
    m.kill(2, ["uji"])
    rep = night(m, soul={1: [2]})
    assert m.p(2).alive and m.p(2).hp == 1
    assert rep["revived"] == [2]
    assert m.p(1).st["uses"]["revive"] == 0


def test_dream_night_cancels_soulweaver_revival():
    m = make_match(pad(["Soulweaver", "Penerawang", "Dream Maker"]))
    m.kill(2, ["uji"])
    rep = night(m, (3, "dream"), soul={1: [2]})
    assert not m.p(2).alive and rep.get("revived") is None
    assert m.p(1).st["uses"]["revive"] == 1                        # kesempatan tidak hangus


def test_soulweaver_revives_people_who_died_this_very_night():
    m = make_match(pad(["Soulweaver", "Penerawang", "Werewolf", "Sorcerer"]))
    rep = night(m, (3, "claw", [2]), (4, "sorc_attack", [2]), soul={1: [2]})
    assert 2 in rep["died"] and m.p(2).alive and m.p(2).hp == 1     # urutan 8: setelah pemeriksaan kematian


def test_preview_deaths_matches_actual_deaths_and_does_not_mutate():
    m = make_match(pad(["Werewolf", "Penerawang", "Sorcerer", "Warga Desa Pria"]))
    submit_night(m, m.p(1), "claw", {"targets": [2]})
    submit_night(m, m.p(3), "sorc_attack", {"targets": [2]})
    submit_night(m, m.p(1), "claw", {"targets": [4]})
    preview = preview_deaths(m)
    assert all(x.alive for x in m.players)                         # tidak mengubah state asli
    rep = resolve_night(m)
    assert preview == sorted(rep["died"])


# ---------------------------------------------------------------- netral
def test_vampir_heals_by_actual_drain_and_counts_kills():
    m = make_match(pad(["Vampir", "Penerawang"]))
    night(m, (1, "drain", [2]))
    assert m.p(2).hp == 7 and m.p(1).hp == 4                       # 0,3 diisap
    m = make_match(pad(["Vampir", "Sorcerer"]))                   # Sorcerer HP 0,2: hanya 0,2 yang berhasil diisap
    night(m, (1, "drain", [2]))
    assert not m.p(2).alive
    assert m.p(1).hp == 3 and m.p(1).st["drain_kills"] == 1


def test_vampir_loses_life_when_it_does_not_drain():
    m = make_match(pad(["Vampir", "Penerawang"]))
    rep = night(m)
    assert not m.p(1).alive and "starve" in rep["died"][1]
    assert "mengering dan layu" in m.death_line(1)


def test_cassel_absorbs_01_from_everyone_above_03():
    m = make_match(pad(["Cassel", "Penerawang", "Sorcerer"]))     # Sorcerer HP 0,2 tidak dihisap
    night(m)
    assert m.p(1).hp == 5 + 9                                      # 9 pemain lain ber-HP > 0,3
    assert m.p(2).hp == 9 and m.p(3).hp == 2


def test_myth_recruits_legend_and_legend_dies_with_myth():
    m = make_match(pad(["Myth", "Penerawang"]))
    night(m, (1, "recruit", [2]))
    p2 = m.p(2)
    assert (p2.role, p2.faction, p2.votes) == ("Legend", "neutral", 1)
    assert m.knowledge[2][1] == "Myth" and m.knowledge[1][2] == "Legend"
    assert m.p(1).st["uses"]["recruit"] == 1
    m.kill(1, ["uji"])
    assert not p2.alive                                            # Myth mati -> semua Legend mati


def test_myth_second_recruit_unlocks_on_night_3():
    m = make_match(pad(["Myth", "Penerawang"]))
    night(m, (1, "recruit", [2]))
    m.night_no = 2
    assert not any(s["id"] == "recruit" for s in night_slots(m, m.p(1)))
    m.night_no = 3
    assert any(s["id"] == "recruit" for s in night_slots(m, m.p(1)))


def test_legend_kills_with_1_physical_damage():
    m = make_match(pad(["Legend", "Penerawang", "Penjaga"]))
    night(m, (1, "legend_kill", [2]))
    assert not m.p(2).alive
    m = make_match(pad(["Legend", "Penerawang", "Penjaga"]))
    night(m, (1, "legend_kill", [2]), (3, "protect", [2]))
    assert m.p(2).alive


def test_survivor_althea_immunity_prevents_one_death():
    m = make_match(pad(["Werewolf", "Survivor", "Sorcerer"]))
    m.p(2).st["immune"] = 1
    night(m, (1, "claw", [2]), (3, "sorc_attack", [2]))
    assert m.p(2).alive and m.p(2).hp == 1 and m.p(2).st["immune"] == 0


# ---------------------------------------------------------------- pagi, warisan, Althea
def test_warga_pria_regenerates_each_morning_up_to_max():
    m = make_match(pad(["Warga Desa Pria"]))
    m.night_no = 2
    m.p(1).hp = 8
    morning(m)
    assert m.p(1).hp == 9
    m.p(1).hp = 15
    morning(m)
    assert m.p(1).hp == 15


def test_awakening_inherits_only_from_dead_good_players():
    m = make_match(pad(["Awakening", "Penerawang", "Werewolf"]))
    m.kill(2, ["uji"])
    assert m.p(1).st["inherit"] == {"divine": 1}
    assert "divine@inh" in [s["id"] for s in night_slots(m, m.p(1))]
    m.kill(3, ["uji"])
    assert m.p(1).st["inherit"] == {"divine": 1}


def test_awakening_may_use_only_one_inherited_skill_per_night_and_others_show_locked():
    from app.play.abilities import slot_status
    m = make_match(pad(["Awakening", "Penerawang", "Penjaga", "Werewolf"]))
    m.kill(2, ["uji"])
    m.kill(3, ["uji"])
    assert m.p(1).st["inherit"] == {"divine": 1, "protect": 1}
    slots = {s["id"]: s for s in night_slots(m, m.p(1))}
    assert {"divine@inh", "protect@inh"} <= set(slots)
    assert all(slot_status(m, m.p(1), s)["status"] == "open" for s in slots.values())
    submit_night(m, m.p(1), "protect@inh", {"targets": [1]})
    assert slot_status(m, m.p(1), slots["divine@inh"])["status"] == "locked"
    with pytest.raises(ValueError):
        submit_night(m, m.p(1), "divine@inh", {"targets": [4]})
    submit_night(m, m.p(1), "protect@inh", {"skip": True})              # melepas pilihan -> boleh ganti
    assert slot_status(m, m.p(1), slots["divine@inh"])["status"] == "open"


def test_althea_attach_binds_life_and_team_to_host():
    m = make_match(pad(["Althea", "Penerawang", "Werewolf"]))
    night(m, (1, "attach", [2]))
    assert m.p(1).st["host"] == 2 and m.p(1).votes == 0
    assert m.p(2).st["althea"]["vote"] is True
    assert m.team(m.p(1)) == "good"
    dead = m.kill(2, ["uji"])
    assert set(dead) == {1, 2}


def test_althea_cannot_attach_twice_or_to_another_althea():
    m = make_match(pad(["Althea", "Penerawang"]))
    with pytest.raises(ValueError):
        night(m, (1, "attach", [1]))
    night(m, (1, "attach", [2]))
    assert not any(s["id"] == "attach" for s in night_slots(m, m.p(1)))


# ---------------------------------------------------------------- validasi pengiriman aksi
def test_invalid_night_submissions_are_rejected():
    m = make_match(pad(["Werewolf", "Penerawang"]))
    with pytest.raises(ValueError):
        submit_night(m, m.p(1), "claw", {"targets": [1]})            # tidak boleh menyerang diri sendiri
    with pytest.raises(ValueError):
        submit_night(m, m.p(1), "claw", {"targets": [2, 3]})         # satu target saja
    with pytest.raises(ValueError):
        submit_night(m, m.p(1), "claw", {"targets": [99]})           # target tidak ada
    with pytest.raises(ValueError):
        submit_night(m, m.p(2), "claw", {"targets": [1]})            # bukan kemampuan role ini
    m.kill(3, ["uji"])
    with pytest.raises(ValueError):
        submit_night(m, m.p(1), "claw", {"targets": [3]})            # target sudah mati


def test_evil_team_may_attack_each_other_only_on_night_1():
    m = make_match(pad(["Werewolf", "Sorcerer", "Penerawang"]))
    assert 2 in next(s for s in night_slots(m, m.p(1)) if s["id"] == "claw")["targets"]
    m.night_no = 2
    assert 2 not in next(s for s in night_slots(m, m.p(1)) if s["id"] == "claw")["targets"]


# ---------------------------------------------------------------- Mata-mata penyusup
def claw_targets(m, seat=1):
    return next(s for s in night_slots(m, m.p(seat)) if s["id"] == "claw")["targets"]


def test_night_one_the_spy_can_be_attacked_like_anyone_else():
    m = make_match(pad(["Werewolf", "Mata-mata", "Sorcerer"]))
    assert 2 in claw_targets(m) and 3 in claw_targets(m)           # belum ada roster rekan: malam 1 semua bisa diserang
    night(m, (1, "claw", [2]))
    assert m.p(2).hp == 2


def test_spy_joins_the_evil_roster_with_a_fake_role_and_cannot_be_targeted_from_night_two():
    m = make_match(pad(["Werewolf", "Mata-mata", "Sorcerer", "Greed"]))
    night(m)
    morning(m)                                                       # pagi 1: roster dibentuk
    fake = m.spy_fake[2]
    real_evil = {x.role for x in m.players if x.faction == "evil"}
    assert fake not in real_evil and ROLE_BY_NAME[fake].faction == "evil"      # role palsu: Tim Jahat tetapi bukan salah satu dari ketiganya
    for e in (1, 3, 4):
        assert 2 in m.evil_mates[e] and m.knowledge[e][2] == fake
        assert any(f"pemain 2 ({fake})" in n["text"] for n in m.notes[e])
    m.night_no = 2
    for seat in (1, 3, 4):
        assert 2 not in next(s for s in night_slots(m, m.p(seat)) if s["id"] in ("claw", "sorc_attack", "greed_attack"))["targets"]


def test_sorcerer_divining_the_spy_from_night_two_exposes_it_to_the_whole_evil_team():
    m = make_match(pad(["Werewolf", "Mata-mata", "Sorcerer"]))
    night(m)
    morning(m)
    m.night_no = 2
    night(m, (3, "sorc_divine", [2]))
    assert 2 not in m.spy_fake and all(2 not in mates for mates in m.evil_mates.values())
    assert m.knowledge[1][2] == "Mata-mata" and 2 in claw_targets(m)
    assert any("Mata-mata terungkap" in n["text"] for n in m.notes[1])


def test_sorcerer_divining_the_spy_on_night_one_keeps_it_out_of_the_roster():
    m = make_match(pad(["Werewolf", "Mata-mata", "Sorcerer"]))
    night(m, (3, "sorc_divine", [2]))
    assert m.sorc_pending_spy
    morning(m)
    assert m.spy_fake == {} and all(2 not in mates for mates in m.evil_mates.values())
    assert any("Sorcerer mengungkap Mata-mata" in n["text"] for n in m.notes[1])
    m.night_no = 2
    assert 2 in claw_targets(m)


def test_spy_visit_is_a_normal_info_action_with_no_special_cancel_message():
    m = make_match(pad(["Mata-mata", "Sorcerer", "Penerawang"]))
    rep = night(m, (2, "sorc_attack", [3]), (1, "visit", [3]))
    assert 3 in rep["died"] and not m.p(3).alive
    assert any("Pengintaian: pemain 3 terbunuh" in n["text"] for n in m.notes[1])
    assert not any("dianggap" in n["text"] or "dibatalkan" in n["text"] for x in m.players for n in m.notes[x.seat])


def test_neutral_and_good_attackers_are_not_blocked_by_spy_shield():
    m = make_match(pad(["Legend", "Mata-mata", "Pemburu"]))
    night(m, (1, "legend_kill", [2]))
    assert not m.p(2).alive
    m = make_match(pad(["Pemburu", "Mata-mata"]))
    night(m, (1, "shoot", [2]))
    assert not m.p(2).alive


def test_instant_actions_cannot_be_changed_after_use():
    m = make_match(pad(["Penerawang", "Werewolf", "Dokter"]))
    submit_night(m, m.p(1), "divine", {"targets": [2]})
    with pytest.raises(ValueError):
        submit_night(m, m.p(1), "divine", {"targets": [3]})

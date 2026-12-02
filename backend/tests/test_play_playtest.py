"""Aturan yang ditambahkan setelah uji coba bermain (v0.15): kutukan Dukun, Pemulihan Massal Cassel, Legend saling kenal,
Trait yang berpihak ke Tim Jahat, imunitas Survivor, Impostor opsional, tanda serangan, kartu peran, dan layar pembagian peran."""
import json
import random

import pytest

from app.play import day, views
from app.play.abilities import althea_attach, expose_spy, myth_team_share, night_slots, submit_night
from app.play.bots import night_choices
from app.play.core import evaluate_win, init_status
from app.play.night import morning, resolve_night
from app.play.room import CARD_CHANCE, INTRO_SECONDS, RoomError
from play_helpers import assert_view_safe, make_match, new_room, night, pad, start_game


def slot_ids(m, seat):
    return [s["id"] for s in night_slots(m, m.p(seat))]


# ================================================================ kutukan Dukun
def test_the_curse_is_optional_and_only_starts_when_chosen():
    m = make_match(pad(["Dukun", "Penerawang"]))
    night(m, (1, "dukun_attack", [2]))                                  # tanpa centang: hanya 0,4 magic damage
    assert m.curses == {} and m.p(2).hp == 6
    m.night_no = 2
    night(m)
    assert m.p(2).hp == 6                                               # tidak ada kutukan yang berjalan
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    assert 2 in m.curses and m.curses[2]["since"] == 2


def test_an_installed_curse_keeps_ticking_by_itself_every_night():
    m = make_match(pad(["Dukun", "Penerawang"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    assert m.p(2).hp == 6
    for n, hp in ((2, 4), (3, 2)):
        m.night_no = n
        night(m)                                                        # Dukun tidak melakukan apa pun, kutukan tetap jalan
        assert m.p(2).hp == hp


def test_the_curse_option_is_explained_and_a_curse_cannot_be_stacked():
    m = make_match(pad(["Dukun", "Penerawang"]))
    m.p(2).hp = m.p(2).max_hp = 40                                      # cukup tebal supaya tidak mati selama pengujian
    slot = next(s for s in night_slots(m, m.p(1)) if s["id"] == "dukun_attack")
    assert slot["flags"][0]["key"] == "curse" and "Pasang kutukan" in slot["flags"][0]["label"] and "kutukan" in slot["desc"]
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.night_no = 2
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    assert m.curses[2]["since"] == 1                                    # tidak ditumpuk/diperbarui
    assert any("tidak bisa ditumpuk" in a["text"] for a in m.alog[1])


def test_the_hold_prompt_exists_only_while_a_curse_is_active():
    m = make_match(pad(["Dukun", "Penerawang"]))
    assert "curse_hold" not in slot_ids(m, 1)
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.night_no = 2
    slot = next(s for s in night_slots(m, m.p(1)) if s["id"] == "curse_hold")
    assert slot["targets"] == [2] and slot["kind"] == "pick" and slot["min"] == 1
    m.kill(2, ["uji"])
    assert "curse_hold" not in slot_ids(m, 1)                           # korban sudah gugur


def test_a_held_curse_does_nothing_that_night_and_resumes_the_next():
    m = make_match(pad(["Dukun", "Penerawang"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.night_no = 2
    night(m, (1, "curse_hold", [2]))
    assert m.p(2).hp == 6 and 2 in m.curses                              # ditahan: tidak ada damage, kutukan tidak hilang
    m.night_no = 3
    night(m)
    assert m.p(2).hp == 4
    assert any("menahan" in e["text"] for e in m.timeline) and any("menahan kutukan" in a["text"] for a in m.alog[1])


def test_holding_a_curse_on_a_thorn_protects_a_dying_dukun_from_the_reflection():
    def setup():
        m = make_match(pad(["Dukun", "Thorn"]))
        night(m, (1, "dukun_attack", [2], None, ["curse"]))
        m.p(1).hp = 1                                                    # Dukun sekarat (kena pantulan serangan langsungnya)
        m.p(2).hp = 9
        m.night_no = 2
        return m
    m = setup()
    night(m)                                                             # kutukan berjalan -> memantul ke Dukun
    assert not m.p(1).alive and "thorn" in m.p(1).st["death_causes"]
    m = setup()
    night(m, (1, "curse_hold", [2]))                                     # ditahan -> tidak ada damage, tidak ada pantulan
    assert m.p(1).alive and m.p(1).hp == 1 and m.p(2).hp == 9


def test_when_the_dukun_dies_each_curse_applies_one_more_night_then_stops():
    m = make_match(pad(["Dukun", "Penerawang", "Pemburu"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))                  # malam 1: 0,4 + kutukan terpasang -> HP 0,6
    assert m.p(2).hp == 6
    m.night_no = 2
    night(m, (3, "shoot", [1]))                                          # Dukun gugur malam ini; kutukan tetap jalan pada malam ini (-0,2)
    assert not m.p(1).alive and m.p(2).hp == 4 and m.curses[2].get("final")
    m.night_no = 3
    night(m)                                                             # satu kali lagi malam berikutnya
    assert m.p(2).hp == 2 and m.curses == {}
    m.night_no = 4
    night(m)
    assert m.p(2).hp == 2                                                # lalu berhenti


def test_a_dukun_voted_out_by_day_also_ends_the_curse_after_one_more_night():
    m = make_match(pad(["Dukun", "Penerawang"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.kill(1, ["vote"])
    m.night_no = 2
    night(m)
    assert m.p(2).hp == 4 and m.curses == {}


def test_a_curse_stops_when_its_target_dies_and_does_not_resume_if_revived():
    m = make_match(pad(["Dukun", "Penerawang"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.kill(2, ["uji"])
    assert 2 not in m.curses
    m.p(2).alive, m.p(2).hp = True, 1                                    # dihidupkan kembali
    m.night_no = 2
    night(m)
    assert m.p(2).hp == 1                                                # kutukan tidak berlanjut


def test_a_dukun_revived_in_the_same_night_keeps_his_curses_running():
    m = make_match(pad(["Dukun", "Penerawang", "Pemburu", "Soulweaver"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.night_no = 2
    night(m, (3, "shoot", [1]), soul={4: [1]})
    assert m.p(1).alive and not m.curses[2].get("final")


def test_dream_night_burns_the_final_curse_tick():
    m = make_match(pad(["Dukun", "Penerawang", "Dream Maker"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.kill(1, ["vote"])
    m.night_no = 2
    night(m, (3, "dream"))
    assert m.p(2).hp == 6 and m.curses == {}                            # malam mimpi menghabiskan kesempatan terakhir


def test_holding_a_curse_is_not_a_detectable_action():
    m = make_match(pad(["Dukun", "Penerawang", "Warga Desa Pria"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.night_no = 2
    night(m, (1, "curse_hold", [2]), (3, "detect"))
    assert m.p(3).st["detect_list"] == []                                # tidak ada "aksi" yang bisa dideteksi


def test_a_recruited_dukun_stops_cursing_after_one_more_night():
    m = make_match(pad(["Dukun", "Penerawang", "Myth"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.night_no = 2
    night(m, (3, "recruit", [1]))
    assert m.p(1).role == "Legend" and m.curses[2].get("final")


# ================================================================ Cassel: Pemulihan Massal
def test_cassel_mass_heal_restores_everyone_and_cassel_gains_per_eliminated_player():
    m = make_match(pad(["Cassel", "Penerawang", "Werewolf"]))
    m.p(2).hp, m.p(3).hp = 3, 5
    for s in (4, 5, 6):
        m.kill(s, ["uji"])
    rep = night(m, (1, "mass_heal"))
    for x in m.alive():
        if x.seat != 1:
            assert x.hp == x.max_hp, f"seat {x.seat} belum maksimal"
    # HP Cassel: 0,5 + 0,6 (drain pasif dari 6 pemain ber-HP > 0,3) + 0,3 (3 pemain tereliminasi)
    assert m.p(1).hp == 5 + 6 + 3
    assert m.p(1).st["uses"]["mass_heal"] == 0 and "mass_heal" not in slot_ids(m, 1)      # sekali seumur game
    assert rep["died"] == {}
    assert any("Pemulihan Massal" in e["text"] for e in m.timeline) and any("Pemulihan Massal" in a["text"] for a in m.alog[1])
    assert any("memulihkan HP-mu hingga maksimal" in n["text"] for n in m.notes[2])   # pemain tahu HP-nya pulih, bukan siapa pelakunya
    assert not any("Cassel" in n["text"] for n in m.notes[2])


def test_cassel_own_healing_is_capped_at_its_maximum():
    m = make_match(pad(["Cassel"]))
    m.p(1).hp = 29
    for s in range(2, 8):
        m.kill(s, ["uji"])
    night(m, (1, "mass_heal"))
    assert m.p(1).hp == 30


def test_mass_heal_is_cancelled_by_dream_night_and_not_spent():
    m = make_match(pad(["Cassel", "Penerawang", "Dream Maker"]))
    m.p(2).hp = 3
    night(m, (3, "dream"), (1, "mass_heal"))
    assert m.p(2).hp == 3 and m.p(1).st["uses"]["mass_heal"] == 1


def test_a_dead_cassel_cannot_use_mass_heal_and_it_is_offered_only_to_cassel():
    m = make_match(pad(["Cassel", "Penerawang"]))
    assert "mass_heal" in slot_ids(m, 1) and "mass_heal" not in slot_ids(m, 2)
    m.kill(1, ["uji"])
    assert slot_ids(m, 1) == []


def test_mass_heal_slot_is_a_confirm_prompt_and_shows_in_the_role_card():
    m = make_match(pad(["Cassel"]))
    slot = next(s for s in night_slots(m, m.p(1)) if s["id"] == "mass_heal")
    assert slot["kind"] == "confirm" and not slot["tap"]
    from app.play import catalog
    assert [s["name"] for s in catalog.card_by_name()["Cassel"]["skills"]] == ["Drain pasif", "Pemulihan Massal"]
    assert catalog.USES_KEY["Pemulihan Massal"] == "mass_heal"


# ================================================================ Myth: Legend saling kenal
def test_every_member_of_the_myth_team_learns_a_new_legend_immediately():
    m = make_match(pad(["Myth", "Penerawang", "Werewolf", "Penjaga"]))
    night(m, (1, "recruit", [2]))
    m.night_no = 3
    night(m, (1, "recruit", [3]))
    a, b = m.p(2), m.p(3)
    assert (a.role, b.role) == ("Legend", "Legend")
    assert m.knowledge[2][3] == "Legend" and m.knowledge[3][2] == "Legend"             # sesama Legend
    assert m.knowledge[3][1] == "Myth" and m.knowledge[1][3] == "Legend" and m.knowledge[2][1] == "Myth"
    assert any("Legend baru direkrut Myth: pemain 3" in n["text"] for n in m.notes[2])
    assert any("pemain 2" in n["text"] and "Legend" in n["text"] for n in m.notes[3])
    assert any("pemain 1" in n["text"] and "Myth" in n["text"] for n in m.notes[3])


def test_legends_and_myth_see_each_other_in_the_player_list():
    room, clock, tokens = start_game(seed=4)
    m = room.m
    myth, l1, l2 = m.p(1), m.p(2), m.p(3)
    for x, role in ((myth, "Myth"), (l1, "Legend"), (l2, "Legend")):
        x.role = x.orig_role = role
        x.faction = "neutral"
        x.st = init_status(role)
    m.knowledge[1][2], m.knowledge[2][1] = "Legend", "Myth"
    myth_team_share(m, myth, l2)
    g = views.game_view(room, 2)
    roles = {p["seat"]: p["role"] for p in g["players"]}
    assert roles[1] == "Myth" and roles[3] == "Legend"
    assert {a["seat"]: a["label"] for a in g["me"]["allies"]} == {1: "Myth-mu", 3: "Sesama Legend"}
    g1 = views.game_view(room, 1)
    assert {a["seat"]: a["label"] for a in g1["me"]["allies"]} == {2: "Legend-mu", 3: "Legend-mu"}


# ================================================================ Trait: berpihak ke Tim Jahat setelah membunuh
def trait_match(kills: int, evil: int = 3, good: int = 3):
    roles = (["Werewolf", "Sorcerer", "Greed"][:evil] + ["Trait"] + ["Penerawang", "Dokter", "Penjaga"][:good])
    m = make_match(pad(roles))
    m.p(len(roles) - good).st["kills"] = kills                      # Trait ada tepat sebelum Tim Baik
    for x in m.players[len(roles):]:
        m.kill(x.seat, ["uji"])
    return m, len(roles) - good


def test_a_trait_that_has_killed_wins_with_evil_without_blocking_or_being_counted():
    m, ts = trait_match(kills=1)
    win = evaluate_win(m)
    assert win and win["key"] == "evil"                              # 3 jahat >= 3 baik; Trait hidup tidak menghalangi dan tidak dihitung
    assert ts in win["winners"] and win["winners"] == [1, 2, 3, ts]
    assert m.nclass(m.p(ts)) == "disruptor" and m.p(ts).faction == "neutral"      # tetap dianggap netral pengganggu


def test_a_trait_that_has_not_killed_counts_as_active_neutral_and_does_not_help_evil():
    m, ts = trait_match(kills=0)
    assert evaluate_win(m) is None                                   # 3 baik + 1 netral aktif > 3 jahat


def test_a_dead_trait_that_killed_still_shares_the_evil_victory_unless_voted_out():
    m, ts = trait_match(kills=1)
    m.kill(ts, ["uji"])
    assert ts in evaluate_win(m)["winners"]
    m2, ts2 = trait_match(kills=1)
    m2.p(ts2).st["voted_out"] = True
    assert ts2 not in evaluate_win(m2)["winners"]


def test_a_killed_trait_still_blocks_a_good_victory_until_eliminated_and_then_does_not_win():
    m, ts = trait_match(kills=1)
    for s in (1, 2, 3):
        m.kill(s, ["uji"])
    assert evaluate_win(m) is None                                   # Tim Baik harus menyingkirkan Trait dulu
    m.kill(ts, ["uji"])
    win = evaluate_win(m)
    assert win["key"] == "good" and ts not in win["winners"]


def test_a_trait_that_never_killed_still_shares_a_good_victory():
    m, ts = trait_match(kills=0)
    for s in (1, 2, 3):
        m.kill(s, ["uji"])
    win = evaluate_win(m)
    assert win["key"] == "good" and ts in win["winners"]


def test_zero_weight_players_have_their_vote_menu_locked_in_the_prompt_view():
    room, clock, tokens = start_game(seed=6)
    m = room.m
    me = m.p(room.seat_of(tokens[0]))
    me.role = me.orig_role = "Trait"
    me.faction = "neutral"
    me.votes = 0
    me.st = init_status("Trait")
    day.new_vote(m)
    room.phase = "voting"
    prompt = next(p for p in views.game_view(room, me.seat)["prompts"] if p["id"] == "vote")
    assert prompt["status"] == "locked" and "Jatah votemu 0" in prompt["result"]
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "submit", "prompt_id": "vote", "option": "skip"})
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "submit", "prompt_id": "vote", "skip": True})
    assert me.seat not in m.vote.choices


# ================================================================ Survivor: imunitas malam
def test_survivor_has_a_base_night_immunity_and_both_sides_get_the_messages():
    m = make_match(pad(["Sorcerer", "Survivor", "Werewolf"]))
    assert m.p(2).st["immune"] == 1
    night(m, (1, "sorc_attack", [2]))
    assert m.p(2).alive and m.p(2).hp == 1 and m.p(2).st["immune"] == 0
    assert any(n["text"] == "Kamu diserang! Waspadalah!" for n in m.notes[2])
    assert any(n["text"] == "Penyerangan gagal!" for n in m.notes[1])
    m.night_no = 2
    rep = night(m, (1, "sorc_attack", [2]))
    assert not m.p(2).alive and rep["died"][2] == ["magic"]            # imunitas hanya sekali


def test_survivor_immunity_also_blocks_true_damage_and_adds_up_with_althea():
    from app.play.abilities import althea_attach
    m = make_match(pad(["Pemburu", "Survivor", "Althea"]))            # peluru perak = true damage (Trait tidak bisa menarget Survivor)
    althea_attach(m, m.p(3), m.p(2))
    assert m.p(2).st["immune"] == 2
    night(m, (1, "shoot", [2]))
    assert m.p(2).alive and m.p(2).st["immune"] == 1
    assert m.p(1).alive                                                    # tembakan gagal: Pemburu tidak ikut gugur


def test_survivor_immunity_does_not_stop_a_vote_execution():
    m = make_match(pad(["Survivor"]))
    day.new_vote(m)
    for s in (2, 3, 4):
        day.submit_vote(m, m.p(s), {"option": "vote", "targets": [1]})
    m.p(1).st["uses"]["redirect"] = 0
    res = day.resolve_vote(m, __import__("random").Random(1))
    assert res["eliminated"] == 1 and not m.p(1).alive


# ================================================================ Sorcerer & Thorn: pemeriksaan bug
def test_sorcerer_can_divine_two_players_only_with_an_armed_althea_buff():
    m = make_match(pad(["Sorcerer", "Penerawang", "Werewolf"]))
    with pytest.raises(ValueError):
        submit_night(m, m.p(1), "sorc_divine", {"targets": [2, 3]})
    m.p(1).st["althea"] = {"by": 9, "armed": True, "vote": True, "activated": True, "active_kind": True}
    slot = next(s for s in night_slots(m, m.p(1)) if s["id"] == "sorc_divine")
    assert slot["max"] == 2
    submit_night(m, m.p(1), "sorc_divine", {"targets": [2, 3]})
    assert m.knowledge[1][2] == "Penerawang" and m.knowledge[1][3] == "Werewolf"
    assert not m.p(1).st["althea"]["armed"]                              # buff terpakai


def test_a_dead_thorn_does_not_reflect_anything():
    m = make_match(pad(["Dukun", "Thorn", "Sorcerer"]))
    night(m, (1, "dukun_attack", [2], None, ["curse"]))
    m.night_no = 2
    night(m, (3, "sorc_attack", [2]))                                    # Thorn gugur malam ini
    assert not m.p(2).alive and 2 not in m.curses
    hp = m.p(1).hp
    m.night_no = 3
    night(m)                                                             # tidak ada kutukan/pantulan dari Thorn yang sudah mati
    assert m.p(1).hp == hp
    with pytest.raises(ValueError):
        submit_night(m, m.p(3), "sorc_attack", {"targets": [2]})        # target mati tidak sah


# ================================================================ Impostor opsional & nama merah
def test_impostor_name_turns_red_for_everyone_after_the_first_kill():
    room, clock, tokens = start_game(seed=3, humans=2)
    m = room.m
    imp = next(x for x in m.players if not x.is_bot and x.seat != room.seat_of(tokens[0]))
    imp.role = imp.orig_role = "Impostor"
    imp.faction = "evil"
    imp.st = init_status("Impostor")
    watcher = room.seat_of(tokens[0])
    entry = lambda: next(p for p in views.game_view(room, watcher)["players"] if p["seat"] == imp.seat)
    assert entry()["exposed"] is False
    victim = next(x.seat for x in m.alive() if x.faction == "good" and x.seat != watcher)
    day.impostor_kill(m, imp, victim)
    assert entry()["exposed"] is False                                   # belum terungkap sampai pagi berikutnya
    m.night_no = 2
    morning(m)
    assert entry()["exposed"] is True and entry()["role"] == "Impostor"


def test_impostor_post_vote_prompt_is_optional_and_tap_based():
    room, clock, tokens = start_game(seed=3)
    m = room.m
    me = m.p(room.seat_of(tokens[0]))
    me.role = me.orig_role = "Impostor"
    me.faction = "evil"
    me.st = init_status("Impostor")
    room._post_vote()
    prompt = next(p for p in views.game_view(room, me.seat)["prompts"] if p["id"] == "impostor_kill")
    assert prompt["tap"] is True and prompt["required"] is False and prompt["targets"]
    room.act(tokens[0], {"type": "submit", "prompt_id": "impostor_kill", "skip": True})
    after = next(p for p in views.game_view(room, me.seat)["prompts"] if p["id"] == "impostor_kill")
    assert after["status"] == "submitted" and all(x.alive for x in m.players)
    assert m.morning_queue == []


# ================================================================ tanda serangan (tap foto)
def test_killing_roles_choose_targets_by_tapping_and_the_spy_visit_looks_the_same():
    m = make_match(pad(["Werewolf", "Sorcerer", "Mata-mata", "Penerawang", "Legend", "Vampir"]))
    tap = {sid: next(s for s in night_slots(m, m.p(seat)) if s["id"] == sid)["tap"]
           for seat, sid in ((1, "claw"), (2, "sorc_attack"), (3, "visit"), (5, "legend_kill"), (6, "drain"))}
    assert all(tap.values())
    assert next(s for s in night_slots(m, m.p(4)) if s["id"] == "divine")["tap"] is False       # informasi: lewat menu aksi


def test_attack_marks_are_visible_only_to_the_evil_team_from_night_two_and_include_the_spy():
    room, clock, tokens = start_game(seed=5, humans=3)
    m = room.m
    seats = [room.seat_of(t) for t in tokens]
    setup = {seats[0]: ("Werewolf", "evil"), seats[1]: ("Sorcerer", "evil"), seats[2]: ("Mata-mata", "good")}
    for seat, (role, fac) in setup.items():
        x = m.p(seat)
        x.role, x.orig_role, x.faction, x.st = role, role, fac, init_status(role)
    wolf, sorc, spy = seats
    others = [x.seat for x in m.players if x.seat not in seats]
    for x in m.players:                                   # tidak ada evil lain agar roster hanya {wolf, sorc, spy}
        if x.seat in others and x.faction == "evil":
            x.faction, x.role, x.orig_role, x.st = "good", "Warga Desa Wanita", "Warga Desa Wanita", init_status("Warga Desa Wanita")
    m.night_no = 1
    morning(m)
    m.night_no, room.phase, room.sub = 2, "night", "collect"
    target = others[0]
    submit_night(m, m.p(wolf), "claw", {"targets": [target]})
    submit_night(m, m.p(spy), "visit", {"targets": [target]})
    marks = views.night_marks(room, sorc)
    assert {"from": wolf, "to": target} in marks and {"from": spy, "to": target} in marks
    assert views.night_marks(room, spy) == [] and views.night_marks(room, others[1]) == []
    room.phase = "morning"
    assert views.night_marks(room, sorc) == []


def test_night_one_has_no_marks_because_the_evil_team_does_not_know_each_other_yet():
    room, clock, tokens = start_game(seed=7, humans=1)
    m = room.m
    evil = next(x for x in m.players if x.faction == "evil")
    submit_night(m, evil, next(s["id"] for s in night_slots(m, evil) if s["tap"]), {"targets": [next(
        t for t in night_slots(m, evil)[0]["targets"])]}) if night_slots(m, evil) and night_slots(m, evil)[0]["tap"] else None
    assert all(views.night_marks(room, x.seat) == [] for x in m.players)


# ================================================================ kartu peran & layar pembagian peran
def test_the_intro_phase_shows_roles_before_night_one():
    room, clock, tokens = new_room(seed=2, humans=1)
    room.act(tokens[0], {"type": "start"})
    assert room.phase == "intro"
    g = views.game_view(room, room.seat_of(tokens[0]))
    assert g["phase"] == "intro" and g["me"]["role"] and g["prompts"] == []
    assert "perananmu" in g["status_text"].lower()
    clock.t += INTRO_SECONDS - 1
    room.tick()
    assert room.phase == "intro"
    clock.t += 2
    room.tick()
    assert room.phase == "night" and room.m.night_no == 1


def test_role_card_raises_the_chance_of_getting_that_role_to_about_ninety_percent_and_stays_private():
    hits, runs = 0, 300
    for seed in range(runs):
        room, clock, tokens = new_room(seed=seed, humans=1)
        room.act(tokens[0], {"type": "card", "role": "Werewolf"})
        room.act(tokens[0], {"type": "start"})
        hits += room.m.p(room.seat_of(tokens[0])).role == "Werewolf"
    assert CARD_CHANCE - 0.07 <= hits / runs <= CARD_CHANCE + 0.07
    base = sum(1 for seed in range(runs) if start_role(seed) == "Werewolf")
    assert base / runs < 0.2                                             # tanpa kartu jauh lebih jarang


def start_role(seed):
    room, clock, tokens = new_room(seed=seed, humans=1)
    room.act(tokens[0], {"type": "start"})
    return room.m.p(room.seat_of(tokens[0])).role


def test_role_card_is_only_visible_to_its_owner_and_validated():
    room, clock, tokens = new_room(seed=1, humans=2)
    room.act(tokens[0], {"type": "card", "role": "Dukun"})
    mine, other = views.room_view(room, tokens[0]), views.room_view(room, tokens[1])
    assert mine["me"]["card"] == "Dukun" and other["me"]["card"] is None
    assert "Dukun" not in json.dumps(other)
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "card", "role": "Legend"})         # Legend tidak bisa dipilih
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "card", "role": "Bukan Peran"})
    room.act(tokens[0], {"type": "card", "role": None})
    assert views.room_view(room, tokens[0])["me"]["card"] is None


def test_role_card_keeps_the_composition_valid_and_never_replaces_mandatory_roles():
    for seed in range(60):
        room, clock, tokens = new_room(seed=seed, humans=1)
        room.act(tokens[0], {"type": "card", "role": "Greed"})
        room.act(tokens[0], {"type": "start"})
        roles = [x.role for x in room.m.players]
        assert "Penerawang" in roles and "Sorcerer" in roles and len(roles) == 11 and len(set(roles)) == 11
        assert sum(1 for x in room.m.players if x.faction == "evil") == 3
        assert sum(1 for x in room.m.players if x.faction == "good") == 6


def test_role_card_cannot_be_changed_during_the_game():
    room, clock, tokens = start_game(seed=1)
    with pytest.raises(RoomError):
        room.act(tokens[0], {"type": "card", "role": "Dukun"})


# ================================================================ lini masa & log aksi
def test_timeline_records_detailed_events_and_private_log_never_leaks_other_players_hp():
    m = make_match(pad(["Dokter", "Werewolf", "Penerawang", "Cassel"]))
    night(m, (2, "claw", [3]), (1, "heal", [3]))
    text = " ".join(e["text"] for e in m.timeline)
    assert "menyembuhkan" in text and "HP" in text and "mencakar" in text
    mine = " ".join(a["text"] for a in m.alog[1])
    assert "Kamu merawat" in mine
    assert "Penerawang" not in mine                                      # log pribadi hanya memuat nama, bukan role/HP orang lain


def test_death_messages_merge_multiple_causes():
    m = make_match(pad(["Werewolf", "Penerawang", "Sorcerer", "Dukun"]))
    night(m, (1, "claw", [2]), (3, "sorc_attack", [2]))
    assert "mati tercabik dan terserang energi kelam" in m.death_line(2) or "mati terserang energi kelam dan tercabik" in m.death_line(2)


# ================================================================ Trait & Survivor: saling kenal, Trait tak bisa membunuh Survivor
def test_trait_and_survivor_know_each_other_from_the_start_and_nobody_else_does():
    m = make_match(pad(["Trait", "Survivor", "Penerawang"]))
    assert m.knowledge[1] == {2: "Survivor"} and m.knowledge[2] == {1: "Trait"}
    assert m.knowledge[3] == {} and m.acquainted == [(1, 2)]
    assert any("Survivor" in n["text"] and "tidak bisa membunuhnya" in n["text"] for n in m.notes[1])
    assert any("Trait" in n["text"] and "tidak bisa membunuhmu" in n["text"] for n in m.notes[2])
    assert m.notes[3] == []


def test_no_acquaintance_when_only_one_of_trait_and_survivor_is_in_the_game():
    for roles in (["Trait", "Penerawang"], ["Survivor", "Penerawang"]):
        m = make_match(pad(roles))
        assert m.acquainted == [] and all(not k for k in m.knowledge.values())


def test_trait_cannot_target_or_kill_the_survivor_but_can_kill_anyone_else():
    m = make_match(pad(["Trait", "Survivor", "Penerawang"]))
    slot = next(s for s in night_slots(m, m.p(1)) if s["id"] == "trait_kill")
    assert 2 not in slot["targets"] and 3 in slot["targets"] and "Survivor tidak bisa kamu bunuh" in slot["desc"]
    with pytest.raises(ValueError):
        submit_night(m, m.p(1), "trait_kill", {"targets": [2]})
    assert m.p(2).alive and m.p(2).st["immune"] == 1                       # tidak ada intent yang tersimpan, imunitas utuh
    rep = night(m, (1, "trait_kill", [3]))
    assert rep["died"] == {3: ["trait"]} and m.p(1).revealed


def test_trait_and_survivor_see_each_other_in_views_and_stay_hidden_from_everyone_else():
    room, clock, tokens = start_game(seed=6, humans=3)
    m = room.m
    ts, ss, other = (room.seat_of(t) for t in tokens)
    for x in m.players:                                                     # singkirkan Trait/Survivor bawaan komposisi acak
        if x.seat not in (ts, ss) and x.role in ("Trait", "Survivor"):
            x.role, x.orig_role, x.faction, x.st = "Warga Desa Wanita", "Warga Desa Wanita", "good", init_status("Warga Desa Wanita")
    for seat, role in ((ts, "Trait"), (ss, "Survivor")):
        x = m.p(seat)
        x.role, x.orig_role, x.faction, x.st, x.votes = role, role, "neutral", init_status(role), (0 if role == "Trait" else 2)
    m._acquaint()
    gt, gs, go = (views.game_view(room, s) for s in (ts, ss, other))
    assert {a["seat"]: a["label"] for a in gt["me"]["allies"]} == {ss: "Survivor (saling mengenal, tak bisa kamu bunuh)"}
    assert {a["seat"]: a["label"] for a in gs["me"]["allies"]} == {ts: "Trait (saling mengenal, tak bisa membunuhmu)"}
    assert next(p for p in gt["players"] if p["seat"] == ss)["role"] == "Survivor"
    assert next(p for p in gs["players"] if p["seat"] == ts)["role"] == "Trait"
    assert next(p for p in go["players"] if p["seat"] in (ts, ss))["role"] is None
    assert "Saling kenal" in next(p for p in gt["players"] if p["seat"] == ss)["tags"]
    for tok in tokens:
        assert_view_safe(room, tok)


def test_trait_survivor_acquaintance_is_written_to_the_timeline_when_a_room_starts():
    for seed in range(400):
        room, clock, tokens = new_room(seed=seed)
        room.act(tokens[0], {"type": "card", "role": "Trait"})
        room.act(tokens[0], {"type": "start"})
        roles = {x.role for x in room.m.players}
        if {"Trait", "Survivor"} <= roles:
            assert room.m.acquainted
            assert any("saling mengenal sejak awal" in e["text"] for e in room.m.timeline)
            return
    pytest.fail("tidak ada komposisi dengan Trait dan Survivor dalam 400 seed")


# ================================================================ Althea + Ghost
def ghost_althea(extra=()):
    """Ghost (seat 1) yang ditempeli Althea (seat 2); pemain tambahan mulai dari seat 3."""
    m = make_match(pad(["Ghost", "Althea", *extra]))
    althea_attach(m, m.p(2), m.p(1))
    return m


def test_althea_dies_automatically_when_her_ghost_host_dies():
    m = ghost_althea(["Pemburu"])
    rep = night(m, (3, "shoot", [1]))                                       # peluru perak: Ghost jahat, Pemburu selamat
    assert not m.p(1).alive and not m.p(2).alive and m.p(3).alive
    assert set(rep["died"]) == {1, 2} and rep["died"][2] == ["althea_host"]
    assert "seiring padamnya inangnya" in m.death_line(2)


def test_althea_buff_on_a_ghost_survives_althea_death_so_the_spirit_keeps_the_stronger_attack():
    m = ghost_althea(["Pemburu", "Penerawang"])
    night(m, (3, "shoot", [1]))
    assert not m.p(2).alive and m.p(1).st["ghost_dmg"] == 6 and "althea" in m.p(1).st
    m.night_no = 2
    slot = next(s for s in night_slots(m, m.p(1)) if s["id"] == "ghost_attack")
    assert "0,6" in slot["desc"]
    m.p(4).hp = m.p(4).max_hp = 30
    night(m, (1, "ghost_attack", [4]))
    assert m.p(4).hp == 24                                                  # 0,6 magic damage dari arwah


def test_ghost_keeps_its_althea_buff_when_althea_dies_first_but_other_roles_lose_it():
    m = ghost_althea(["Penerawang"])
    submit_night(m, m.p(2), "althea_activate", {})
    m.kill(2, ["vote"])
    assert m.p(1).alive and m.p(1).st["althea"]["armed"] and m.p(1).st["ghost_dmg"] == 6
    assert "ghost_suicide" in slot_ids(m, 1)                                # buff bunuh diri tetap bisa dipakai
    other = make_match(pad(["Penjaga", "Althea"]))
    althea_attach(other, other.p(2), other.p(1))
    other.kill(2, ["vote"])
    assert "althea" not in other.p(1).st                                    # aturan role lain tidak berubah


def test_ghost_suicide_needs_the_althea_buff_to_be_activated_first():
    m = make_match(pad(["Ghost", "Penerawang"]))
    assert "ghost_suicide" not in slot_ids(m, 1)                            # tanpa Althea
    m = ghost_althea(["Penerawang"])
    assert "ghost_suicide" not in slot_ids(m, 1) and "althea_activate" in slot_ids(m, 2)       # belum diaktifkan
    submit_night(m, m.p(2), "althea_activate", {})
    slot = next(s for s in night_slots(m, m.p(1)) if s["id"] == "ghost_suicide")
    assert slot["tap"] is True and slot["kind"] == "pick" and (slot["min"], slot["max"]) == (1, 1)
    assert 3 in slot["targets"] and 1 not in slot["targets"] and "0,6" in slot["desc"] and "Althea" in slot["desc"]
    assert any("bunuh diri" in n["text"] and "menunggu diaktifkan" in n["text"] for n in m.notes[1])


def test_ghost_suicide_kills_the_ghost_and_the_spirit_attack_lands_the_same_night():
    m = ghost_althea(["Werewolf", "Penerawang"])
    submit_night(m, m.p(2), "althea_activate", {})
    m.p(4).hp = m.p(4).max_hp = 30
    rep = night(m, (1, "ghost_suicide", [4]))
    assert not m.p(1).alive and not m.p(2).alive and m.p(4).alive and m.p(4).hp == 24
    assert set(rep["died"]) == {1, 2} and rep["died"][1] == ["suicide"] and rep["died"][2] == ["althea_host"]
    assert m.death_line(1).startswith("P1 mati bunuh diri.") and "Rolenya: Ghost" in m.death_line(1)
    assert m.p(1).st["althea"]["armed"] is False and m.p(1).st["ghost_dmg"] == 6
    assert any("bunuh diri" in e["text"] and "menyerang" in e["text"] for e in m.timeline)
    assert any("wujud arwah" in n["text"] for n in m.notes[1])
    m.night_no = 2
    assert slot_ids(m, 1) == ["ghost_attack"]                               # kini arwah biasa; bunuh diri tidak bisa diulang
    night(m, (1, "ghost_attack", [4]))
    assert m.p(4).hp == 18


def test_ghost_suicide_attack_can_kill_and_is_credited_to_the_spirit():
    m = ghost_althea(["Werewolf", "Penerawang"])
    submit_night(m, m.p(2), "althea_activate", {})
    m.p(4).hp = 5
    rep = night(m, (1, "ghost_suicide", [4]))
    assert set(rep["died"]) == {1, 2, 4} and rep["died"][4] == ["magic"]


def test_dream_maker_cancels_the_ghost_suicide_without_spending_the_buff():
    m = ghost_althea(["Dream Maker", "Penerawang"])
    submit_night(m, m.p(2), "althea_activate", {})
    before = m.p(4).hp
    night(m, (1, "ghost_suicide", [4]), (3, "dream"))
    assert m.p(1).alive and m.p(2).alive and m.p(4).hp == before
    assert m.p(1).st["althea"]["armed"] and "ghost_suicide" in slot_ids(m, 1)
    assert any("Malam Mimpi membatalkannya" in a["text"] for a in m.alog[1])


def test_ghost_suicide_cannot_target_a_known_evil_mate_from_night_two():
    m = ghost_althea(["Werewolf", "Penerawang"])
    submit_night(m, m.p(2), "althea_activate", {})
    m.night_no = 1
    morning(m)                                                              # roster Tim Jahat terbentuk
    m.night_no = 2
    slot = next(s for s in night_slots(m, m.p(1)) if s["id"] == "ghost_suicide")
    assert 3 not in slot["targets"] and 4 in slot["targets"]


def test_bot_ghost_suicides_only_sometimes_and_only_with_a_known_evil_mate_alive():
    m = ghost_althea(["Werewolf", "Penerawang"])
    submit_night(m, m.p(2), "althea_activate", {})
    solo = [dict(night_choices(m, m.p(1), random.Random(i)))["ghost_suicide"] for i in range(60)]
    assert all(u == {"skip": True} for u in solo)                           # tidak tahu rekan jahat -> tidak pernah bunuh diri
    m.knowledge[1][3] = "Werewolf"
    m.night_no, m.evil_mates = 2, {1: {3}, 3: {1}}                          # roster Tim Jahat sudah terbentuk
    mixed = [dict(night_choices(m, m.p(1), random.Random(i)))["ghost_suicide"] for i in range(200)]
    assert any(not u.get("skip") for u in mixed) and any(u.get("skip") for u in mixed)
    assert all(3 not in u["targets"] for u in mixed if not u.get("skip"))     # tidak pernah menembak rekan sendiri


def test_human_ghost_gets_a_tap_prompt_and_chips_describe_the_buff_before_and_after_althea_dies():
    room, clock, tokens = start_game(seed=3, humans=2)
    m = room.m
    gs, al = (room.seat_of(t) for t in tokens)
    g, a = m.p(gs), m.p(al)
    g.role, g.orig_role, g.faction, g.st, g.votes, g.hp, g.max_hp = "Ghost", "Ghost", "evil", init_status("Ghost"), 1, 1, 10
    a.role, a.orig_role, a.faction, a.st, a.votes, a.hp, a.max_hp = "Althea", "Althea", "neutral", init_status("Althea"), 1, 1, 1
    althea_attach(m, a, g)
    chips = [c["label"] for c in views.game_view(room, gs)["me"]["chips"]]
    assert any("menunggu diaktifkan" in c for c in chips) and any("0,6" in c for c in chips)
    submit_night(m, a, "althea_activate", {})
    prompt = next(p for p in views.game_view(room, gs)["prompts"] if p["id"] == "ghost_suicide")
    assert prompt["tap"] is True and prompt["status"] == "open" and prompt["targets"]
    tgt = prompt["targets"][0]
    room.act(tokens[0] if room.seat_of(tokens[0]) == gs else tokens[1], {"type": "submit", "prompt_id": "ghost_suicide", "targets": [tgt]})
    assert m.intents[gs]["ghost_suicide"]["targets"] == [tgt]
    resolve_night(m)
    chips = [c["label"] for c in views.game_view(room, gs)["me"]["chips"]]
    assert not g.alive and not a.alive
    assert any("0,6" in c for c in chips) and any("Althea sudah gugur" in c for c in chips)
    assert not any("siap dipakai" in c for c in chips)

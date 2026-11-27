"""Kondisi menang dan urutan prioritasnya: Penipu -> Vampir+Cassel -> Myth -> Tim Jahat -> Tim Baik -> Survivor/Trait."""
from app.play.abilities import althea_attach
from app.play.core import evaluate_win
from play_helpers import make_match


def kill(m, *seats):
    for s in seats:
        m.kill(s, ["uji"])


def test_game_continues_while_good_outnumber_evil():
    m = make_match(["Werewolf", "Penerawang", "Dokter"])
    assert evaluate_win(m) is None


def test_evil_wins_when_good_count_is_not_more_than_evil():
    m = make_match(["Werewolf", "Penerawang", "Dokter"])
    kill(m, 3)
    win = evaluate_win(m)
    assert win["key"] == "evil" and win["winners"] == [1]


def test_good_wins_when_all_evil_and_disruptors_are_gone():
    m = make_match(["Werewolf", "Penerawang", "Dokter"])
    kill(m, 1)
    win = evaluate_win(m)
    assert win["key"] == "good" and win["winners"] == [2, 3]


def test_alive_disruptor_blocks_both_good_and_evil_victory():
    m = make_match(["Werewolf", "Penerawang", "Vampir"])
    assert evaluate_win(m) is None                                   # 1 jahat vs 1 baik, tetapi Vampir masih ada
    kill(m, 1)
    assert evaluate_win(m) is None                                   # Tim Baik belum menang selama Vampir hidup


def test_active_neutral_counts_on_the_good_side_of_the_evil_comparison():
    m = make_match(["Werewolf", "Penipu", "Penerawang"])
    assert evaluate_win(m) is None                                   # 1 baik + 1 aktif > 1 jahat
    kill(m, 3)
    assert evaluate_win(m)["key"] == "evil"                          # 0 baik + 1 aktif <= 1 jahat


def test_passive_neutral_is_not_counted_and_rides_along():
    m = make_match(["Werewolf", "Greed", "Penerawang", "Survivor"])
    kill(m, 3)
    win = evaluate_win(m)
    assert win["key"] == "evil" and win["winners"] == [1, 2, 4]


def test_dead_survivor_does_not_share_the_victory():
    m = make_match(["Werewolf", "Penerawang", "Survivor"])
    kill(m, 1, 3)
    assert evaluate_win(m)["winners"] == [2]


def test_penipu_has_the_highest_priority():
    m = make_match(["Werewolf", "Greed", "Penipu"])
    kill(m, 3)
    m.penipu_win = 3                                                 # Tim Jahat juga memenuhi syarat, Penipu tetap lebih dulu
    win = evaluate_win(m)
    assert win["key"] == "penipu" and win["winners"] == [3]


def test_vampir_needs_two_drain_kills_and_to_be_alive():
    m = make_match(["Vampir", "Penerawang", "Dokter"])
    m.p(1).st["drain_kills"] = 1
    assert evaluate_win(m) is None
    m.p(1).st["drain_kills"] = 2
    assert evaluate_win(m)["key"] == "vampir"
    kill(m, 1)
    assert evaluate_win(m) is None or evaluate_win(m)["key"] != "vampir"


def test_cassel_wins_at_exactly_three_hp():
    m = make_match(["Cassel", "Penerawang", "Dokter", "Werewolf"])
    m.p(1).hp = 29
    assert evaluate_win(m) is None
    m.p(1).hp = 30
    win = evaluate_win(m)
    assert win["key"] == "cassel" and win["winners"] == [1]


def test_vampir_and_cassel_win_together_and_beat_myth_and_evil():
    m = make_match(["Vampir", "Cassel", "Myth", "Legend", "Werewolf"])
    m.p(1).st["drain_kills"] = 2
    m.p(2).hp = 30
    win = evaluate_win(m)
    assert win["key"] == "vampir_cassel" and win["winners"] == [1, 2]


def test_myth_and_legend_win_when_everyone_else_is_out():
    m = make_match(["Myth", "Legend", "Survivor", "Werewolf", "Penerawang"])
    assert evaluate_win(m) is None
    kill(m, 4, 5)
    win = evaluate_win(m)
    assert win["key"] == "myth" and win["winners"] == [1, 2, 3]      # Survivor hidup ikut menang


def test_myth_without_a_living_legend_cannot_win():
    m = make_match(["Myth", "Survivor"])
    assert evaluate_win(m) is None


def test_myth_victory_ignores_attached_althea_but_not_free_althea():
    m = make_match(["Myth", "Legend", "Althea", "Penerawang"])
    kill(m, 4)
    assert evaluate_win(m) is None                                   # Althea belum menempel = netral pengganggu
    m = make_match(["Myth", "Legend", "Althea", "Penerawang"])
    althea_attach(m, m.p(3), m.p(4))                                 # menempel pada Penerawang -> ikut mati bersama host
    kill(m, 4)
    assert evaluate_win(m)["key"] == "myth"


def test_trait_shares_good_victory_even_if_dead_unless_it_killed():
    m = make_match(["Werewolf", "Penerawang", "Trait"])
    kill(m, 3, 1)
    win = evaluate_win(m)
    assert win["key"] == "good" and win["winners"] == [2, 3]

    m = make_match(["Werewolf", "Penerawang", "Trait"])
    m.p(3).st["kills"] = 1                                           # sudah membunuh -> netral pengganggu
    kill(m, 1)
    assert evaluate_win(m) is None                                   # Trait hidup menghalangi kemenangan Tim Baik
    kill(m, 3)
    win = evaluate_win(m)
    assert win["key"] == "good" and win["winners"] == [2]


def test_althea_wins_with_her_host_even_when_dead():
    m = make_match(["Werewolf", "Penerawang", "Althea"])
    althea_attach(m, m.p(3), m.p(2))
    assert m.nclass(m.p(3)) == "passive"
    kill(m, 1)
    win = evaluate_win(m)
    assert win["key"] == "good" and win["winners"] == [2, 3]


def test_draw_when_no_side_can_still_win():
    m = make_match(["Survivor"])
    win = evaluate_win(m)
    assert win["key"] == "draw" and win["winners"] == []


def test_every_winner_key_has_a_headline():
    from app.play.core import HEADLINES
    for key in ("good", "evil", "penipu", "vampir", "cassel", "vampir_cassel", "myth", "draw"):
        assert HEADLINES[key]

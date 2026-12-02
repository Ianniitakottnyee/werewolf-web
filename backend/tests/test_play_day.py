"""Aturan voting siang hari dan pembunuhan Impostor (bagian 8 Rangkuman Lengkap)."""
import random

import pytest

from app.play import day
from app.play.abilities import althea_attach
from app.play.night import morning, resolve_night
from play_helpers import make_match, night, pad


def vote(m, seat, target, flags=()):
    return day.submit_vote(m, m.p(seat), {"option": "vote", "targets": [target], "flags": list(flags)})


def choose(m, seat, option):
    return day.submit_vote(m, m.p(seat), {"option": option, "targets": []})


def resolve(m, seed=1):
    return day.resolve_vote(m, random.Random(seed))


def fresh(roles):
    m = make_match(pad(roles))
    day.new_vote(m)
    return m


# ---------------------------------------------------------------- penghitungan suara
def test_plurality_eliminates_and_announces_role_and_votes():
    m = fresh(["Werewolf"])
    for s in (2, 3, 4):
        vote(m, s, 1)
    res = resolve(m)
    assert res["eliminated"] == 1 and not m.p(1).alive
    assert res["totals"][1] == 3 and "dieksekusi warga desa" in res["text"] and "Rolenya: Werewolf" in res["text"]
    assert m.p(1).revealed


def test_tie_eliminates_nobody():
    m = fresh(["Werewolf"])
    vote(m, 2, 1)
    vote(m, 3, 4)
    res = resolve(m)
    assert res["eliminated"] is None and res["tie"]
    assert all(x.alive for x in m.players)


def test_skip_is_compared_with_the_top_vote():
    m = fresh(["Werewolf"])
    vote(m, 2, 1)
    choose(m, 3, "skip")
    choose(m, 4, "skip")
    assert resolve(m)["eliminated"] is None                         # 1 suara <= 2 skip

    m = fresh(["Werewolf"])
    vote(m, 2, 1)
    choose(m, 3, "skip")
    assert resolve(m)["eliminated"] is None                         # sama banyak -> tidak ada eliminasi

    m = fresh(["Werewolf"])
    vote(m, 2, 1)
    vote(m, 3, 1)
    choose(m, 4, "skip")
    assert resolve(m)["eliminated"] == 1                            # 2 suara > 1 skip


def test_abstain_is_not_a_skip():
    m = fresh(["Werewolf"])
    vote(m, 2, 1)
    choose(m, 3, "abstain")
    choose(m, 4, "abstain")
    res = resolve(m)
    assert res["eliminated"] == 1 and res["skips"] == 0 and res["abstains"] >= 2


def test_players_may_vote_for_themselves():
    m = fresh(["Werewolf"])
    vote(m, 1, 1)
    assert resolve(m)["eliminated"] == 1


def test_changing_vote_before_deadline_replaces_the_old_choice():
    m = fresh(["Werewolf"])
    vote(m, 2, 1)
    vote(m, 2, 3)
    res = resolve(m)
    assert res["eliminated"] == 3


def test_no_votes_means_no_elimination():
    m = fresh(["Werewolf"])
    day.fill_abstain(m)
    assert resolve(m)["eliminated"] is None


def test_dead_players_and_wrong_stage_cannot_vote():
    m = fresh(["Werewolf"])
    m.kill(2, ["uji"])
    with pytest.raises(ValueError):
        vote(m, 2, 1)
    m.vote.stage = "review"
    with pytest.raises(ValueError):
        vote(m, 3, 1)
    m.vote.stage = "voting"
    with pytest.raises(ValueError):
        vote(m, 3, 2)                                               # target sudah mati
    with pytest.raises(ValueError):
        day.submit_vote(m, m.p(3), {"option": "vote", "targets": []})
    with pytest.raises(ValueError):
        day.submit_vote(m, m.p(3), {"option": "bukan-pilihan"})


# ---------------------------------------------------------------- bobot suara
def test_survivor_counts_two_votes():
    m = fresh(["Survivor"])
    vote(m, 1, 2)                                                    # bobot 2
    vote(m, 3, 4)                                                    # bobot 1
    res = resolve(m)
    assert res["eliminated"] == 2 and res["totals"][2] == 2


def test_trait_and_myth_have_no_voting_weight_and_their_vote_menu_is_disabled():
    m = fresh(["Trait", "Myth"])
    for seat in (1, 2):
        assert day.weight(m, m.p(seat)) == 0 and day.vote_block_reason(m, m.p(seat))
        for call in (lambda: vote(m, seat, 3), lambda: choose(m, seat, "skip"), lambda: choose(m, seat, "abstain")):
            with pytest.raises(ValueError):
                call()                                               # jatah vote 0: vote, skip, maupun abstain ditolak server
    assert m.vote.choices == {}
    for x in m.alive():                                              # semua pemain lain memilih -> sesi boleh selesai tanpa menunggu 0-vote
        if x.seat > 2:
            choose(m, x.seat, "skip")
    assert day.all_voted(m)
    day.fill_abstain(m)
    res = resolve(m)
    assert res["eliminated"] is None and res["skips"] == 9           # skip Trait/Myth tidak ikut dihitung


def test_trait_with_althea_gets_one_vote_and_a_zero_weight_host_can_only_vote_with_althea():
    m = fresh(["Trait", "Althea", "Myth", "Althea"])
    althea_attach(m, m.p(2), m.p(1))
    assert day.weight(m, m.p(1)) == 1 and day.vote_block_reason(m, m.p(1)) is None
    vote(m, 1, 5)                                                    # Trait + Althea: bobot 1
    assert day.tally(m)["totals"] == {5: 1}
    # Myth (bobot 0) yang punya Althea: menu terbuka tetapi hanya sah dengan vote tambahan Althea
    m2 = fresh(["Myth", "Althea"])
    althea_attach(m2, m2.p(2), m2.p(1))
    assert day.weight(m2, m2.p(1)) == 0 and day.vote_block_reason(m2, m2.p(1)) is None
    with pytest.raises(ValueError):
        vote(m2, 1, 5)
    with pytest.raises(ValueError):
        choose(m2, 1, "skip")
    vote(m2, 1, 5, flags=["althea"])
    assert day.tally(m2)["totals"] == {5: 1}


def test_althea_gives_host_one_extra_vote_used_once():
    m = fresh(["Penerawang", "Althea"])
    althea_attach(m, m.p(2), m.p(1))
    assert m.p(2).votes == 0                                         # Althea sendiri tidak punya suara
    vote(m, 1, 5, flags=["althea"])                                  # bobot 1 + 1
    vote(m, 3, 6)
    res = resolve(m)
    assert res["eliminated"] == 5 and res["totals"][5] == 2
    assert m.p(1).st["althea"]["vote"] is False
    day.new_vote(m)
    with pytest.raises(ValueError):
        vote(m, 1, 5, flags=["althea"])                              # vote tambahan sudah habis


def test_althea_vote_flag_rejected_without_attachment():
    m = fresh(["Penerawang"])
    with pytest.raises(ValueError):
        vote(m, 1, 5, flags=["althea"])


# ---------------------------------------------------------------- kemampuan siang
def test_override_decides_the_elimination_and_is_spent():
    m = fresh(["Warga Desa Wanita"])
    vote(m, 2, 3)
    vote(m, 4, 3)
    day.special(m, m.p(1), "override", {"targets": [5]})
    res = resolve(m)
    assert res["eliminated"] == 5 and res["text"].startswith("Override Warga Desa Wanita!")
    assert m.p(1).st["uses"]["override"] == 0
    day.new_vote(m)
    with pytest.raises(ValueError):
        day.special(m, m.p(1), "override", {"targets": [6]})        # hanya sekali


def test_override_cannot_target_self_or_dead():
    m = fresh(["Warga Desa Wanita"])
    with pytest.raises(ValueError):
        day.special(m, m.p(1), "override", {"targets": [1]})
    m.kill(5, ["uji"])
    with pytest.raises(ValueError):
        day.special(m, m.p(1), "override", {"targets": [5]})


def test_hakim_trial_restricts_candidates_resets_votes_and_is_single_use():
    m = fresh(["Hakim"])
    vote(m, 2, 5)
    m.vote.stage = "review"
    day.special(m, m.p(1), "trial", {"targets": [2, 3, 4]})
    v = m.vote
    assert v.candidates == [2, 3, 4] and v.choices == {} and v.stage == "voting" and v.round_no == 2
    assert m.p(1).st["uses"]["trial"] == 0
    with pytest.raises(ValueError):
        vote(m, 5, 6)                                                # bukan kandidat
    with pytest.raises(ValueError):
        choose(m, 5, "skip")                                         # skip tidak ada di sidang
    vote(m, 5, 2)
    vote(m, 6, 2)
    assert resolve(m)["eliminated"] == 2
    day.new_vote(m)
    m.vote.stage = "review"
    with pytest.raises(ValueError):
        day.special(m, m.p(1), "trial", {"targets": [3, 4]})


def test_hakim_trial_needs_two_to_four_other_living_candidates():
    m = fresh(["Hakim"])
    m.vote.stage = "review"
    for bad in ([2], [2, 3, 4, 5, 6], [1, 2], [2, 2], [2, 99]):
        with pytest.raises(ValueError):
            day.special(m, m.p(1), "trial", {"targets": bad})
    assert m.p(1).st["uses"]["trial"] == 1                           # percobaan gagal tidak menghabiskan kemampuan


def test_hakim_trial_cancels_override_without_spending_it():
    m = fresh(["Warga Desa Wanita", "Hakim"])
    day.special(m, m.p(1), "override", {"targets": [5]})
    m.vote.stage = "review"
    day.special(m, m.p(2), "trial", {"targets": [3, 4]})
    assert m.vote.override is None and m.p(1).st["uses"]["override"] == 1       # 8.6


def test_penghasut_can_only_vote_or_abstain_in_a_trial():
    m = fresh(["Hakim", "Penghasut"])
    m.vote.stage = "review"
    day.special(m, m.p(1), "trial", {"targets": [3, 4]})
    choose(m, 2, "abstain")
    with pytest.raises(ValueError):
        choose(m, 2, "store")


def test_penghasut_cancel_ends_the_session_without_execution_or_revote_and_is_single_use():
    m = fresh(["Penghasut"])
    vote(m, 2, 3)
    vote(m, 4, 3)
    day.special(m, m.p(1), "cancel", {})
    assert m.vote.cancelled and m.vote.round_no == 1 and m.p(1).st["uses"]["cancel"] == 0     # tidak ada voting ulang
    res = resolve(m)
    assert res["eliminated"] is None and res["cancelled"] and res["text"] == "Sesi voting dibatalkan! Hari ini tidak ada yang dieksekusi."
    assert all(x.alive for x in m.players)
    with pytest.raises(ValueError):
        day.special(m, m.p(1), "cancel", {})
    with pytest.raises(ValueError):
        day.special(m, m.p(2), "cancel", {})                         # bukan Penghasut


def test_penghasut_store_becomes_damage_once_per_voting_session():
    m = fresh(["Penghasut"])
    choose(m, 1, "store")
    assert m.p(1).st["stored"] == 1
    with pytest.raises(ValueError):
        vote(m, 1, 2)                                                # suara tersimpan terkunci
    with pytest.raises(ValueError):
        choose(m, 2, "store")                                        # hanya Penghasut
    with pytest.raises(ValueError):
        choose(m, 1, "store")                                        # tidak bisa menyimpan dua kali di sesi yang sama
    assert m.p(1).st["stored"] == 1
    day.new_vote(m)                                                  # hari berikutnya: boleh lagi
    choose(m, 1, "store")
    assert m.p(1).st["stored"] == 2


def test_survivor_redirects_elimination_once_and_never_to_itself():
    m = fresh(["Survivor"])
    vote(m, 2, 1)
    vote(m, 3, 1)
    res = resolve(m, seed=3)
    assert m.p(1).alive and res["eliminated"] not in (None, 1)
    assert m.p(1).st["uses"]["redirect"] == 0
    day.new_vote(m)
    others = [x.seat for x in m.alive() if x.seat != 1][:2]
    for s in others:
        vote(m, s, 1)
    assert resolve(m)["eliminated"] == 1                             # pengalihan hanya sekali


# ---------------------------------------------------------------- penipu, trait
def test_penipu_voted_out_wins_and_takes_priority():
    from app.play.core import evaluate_win
    m = make_match(["Werewolf", "Penerawang", "Penipu", "Survivor"])
    day.new_vote(m)
    vote(m, 1, 3)
    vote(m, 2, 3)
    resolve(m)
    win = evaluate_win(m)
    assert win["key"] == "penipu" and win["winners"] == [3, 4]       # Survivor hidup ikut menang


def test_penipu_wins_on_tie_only_when_althea_is_attached():
    from app.play.core import evaluate_win
    m = make_match(["Penipu", "Althea", "Werewolf", "Penerawang", "Dokter"])
    day.new_vote(m)
    vote(m, 3, 1)
    vote(m, 4, 5)
    resolve(m)
    assert m.penipu_win is None                                      # seri biasa: tidak menang

    m = make_match(["Penipu", "Althea", "Werewolf", "Penerawang", "Dokter"])
    althea_attach(m, m.p(2), m.p(1))
    day.new_vote(m)
    vote(m, 3, 1)
    vote(m, 4, 5)
    resolve(m)
    assert m.penipu_win == 1 and evaluate_win(m)["key"] == "penipu"


def test_trait_eliminated_by_vote_does_not_share_a_good_victory():
    from app.play.core import evaluate_win
    m = make_match(["Werewolf", "Penerawang", "Trait"])
    day.new_vote(m)
    vote(m, 1, 3)
    vote(m, 2, 3)
    resolve(m)
    assert m.p(3).st["voted_out"]
    m.kill(1, ["uji"])
    win = evaluate_win(m)
    assert win["key"] == "good" and win["winners"] == [2]


# ---------------------------------------------------------------- Impostor
def test_impostor_kill_targets_and_delayed_reveal():
    m = make_match(pad(["Impostor", "Werewolf", "Mata-mata", "Penerawang"]))
    imp = m.p(1)
    targets = day.impostor_targets(m, imp)
    assert 2 not in targets and 3 in targets and 4 in targets        # bukan sekutu; Mata-mata tetap di daftar (tidak bisa dikenali)
    day.impostor_kill(m, imp, 4)
    assert not m.p(4).alive and imp.st["kills"] == 1
    assert "mati dibunuh impostor" in m.morning_queue[0] and "Rolenya: Penerawang" in m.morning_queue[0]
    with pytest.raises(ValueError):
        day.impostor_kill(m, imp, 2)
    assert not imp.revealed
    m.night_no = 2
    morning(m)
    assert imp.revealed                                              # terungkap pagi berikutnya


def test_impostor_can_kill_the_spy_on_night_one_but_not_once_it_infiltrated_the_roster():
    m = make_match(pad(["Impostor", "Werewolf", "Mata-mata", "Penerawang"]))
    imp = m.p(1)
    assert 3 in day.impostor_targets(m, imp)                         # sebelum roster terbentuk semua bisa jadi korban (malam 1)
    m.night_no = 1
    morning(m)                                                       # pagi 1: Mata-mata tampil sebagai rekan palsu
    assert 3 in m.evil_mates[1] and 3 not in day.impostor_targets(m, imp)
    m.night_no = 2
    from app.play.abilities import expose_spy
    expose_spy(m, m.p(3))                                            # Sorcerer mengungkapnya: kini boleh diserang
    assert 3 in day.impostor_targets(m, imp)
    day.impostor_kill(m, imp, 3)
    assert not m.p(3).alive


def test_impostor_kill_is_optional():
    m = make_match(pad(["Impostor", "Werewolf", "Penerawang"]))
    imp = m.p(1)
    assert day.impostor_targets(m, imp)                              # ada target, tetapi tidak ada pembunuhan otomatis
    assert imp.st["kills"] == 0 and all(x.alive for x in m.players)


def test_impostor_victim_cannot_be_saved_by_victim_skill():
    m = make_match(pad(["Impostor", "Penerawang", "Victim"]))
    day.impostor_kill(m, m.p(1), 2)
    night(m, (3, "sacrifice"))
    assert not m.p(2).alive                                          # 10.2


def test_althea_buff_conceals_impostor_identity():
    m = make_match(pad(["Impostor", "Penerawang"]))
    m.p(1).st["conceal"] = True
    day.impostor_kill(m, m.p(1), 2)
    m.night_no = 2
    morning(m)
    assert not m.p(1).revealed


# ---------------------------------------------------------------- Warga Desa Pria
def test_detect_follow_up_lists_active_players_and_reveals_one_action():
    m = make_match(pad(["Warga Desa Pria", "Werewolf", "Penerawang", "Dokter"]))
    night(m, (1, "detect"), (2, "claw", [4]), (3, "divine", [2]))
    p1 = m.p(1)
    assert p1.st["detect_list"] == [2, 3]
    assert day.info_prompts(m, p1)[0]["targets"] == [2, 3]
    with pytest.raises(ValueError):
        day.submit_info(m, p1, "detect_pick", {"targets": [4]})      # Dokter tidak beraksi
    txt = day.submit_info(m, p1, "detect_pick", {"targets": [2]})
    assert "menyerang" in txt and "pemain 4" in txt
    assert "detect_list" not in p1.st


def test_resolve_night_without_actions_is_quiet():
    m = make_match(pad(["Werewolf", "Penerawang"]))
    rep = resolve_night(m)
    assert rep["died"] == {} and rep["active"] == []

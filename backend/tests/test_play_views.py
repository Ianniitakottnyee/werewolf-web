"""Kerahasiaan informasi: view per pemain tidak boleh membocorkan role, HP, aksi, atau catatan pemain lain."""
import json

from app.play import views
from app.play.abilities import ROLE_ABS, althea_attach, submit_night
from app.play.night import morning, resolve_night
from play_helpers import assert_view_safe, entitled, new_room, run_until, start_game


def role_seat(room, role):
    return next(x.seat for x in room.m.players if x.role == role)


def view(room, seat):
    return views.game_view(room, seat)


def role_in(g, seat):
    return next(p["role"] for p in g["players"] if p["seat"] == seat)


# ---------------------------------------------------------------- dasar
def test_outsider_and_invalid_tokens_see_no_game_data():
    room, clock, tokens = start_game(seed=1)
    for tok in (None, "ngawur"):
        v = views.room_view(room, tok)
        assert v["me"]["seat"] is None and not v["me"]["token_valid"] and v["game"] is None
        assert v["status"] == "playing" and v["last_result"] is None
        assert "players" not in json.dumps(v)                       # tidak ada daftar pemain/role untuk orang luar


def test_each_player_only_knows_their_own_role_at_the_start():
    room, clock, tokens = start_game(seed=2, humans=3)
    for tok in tokens:
        v = assert_view_safe(room, tok)
        g = v["game"]
        me = v["me"]["seat"]
        known = [p for p in g["players"] if p["role"]]
        assert [p["seat"] for p in known] == [me]
        assert g["me"]["role"] == room.m.p(me).role and g["me"]["allies"] == []
        assert all(p["hp"] is None for p in g["players"] if p["seat"] != me)
        assert g["players"][me - 1]["hp"] == g["me"]["hp"]


def test_team_bar_does_not_depend_on_the_game_state():
    room, clock, tokens = start_game(seed=2)
    g1 = views.game_view(room, 1)
    room.m.kill(5, ["uji"])
    room.m.kill(6, ["uji"])
    assert views.game_view(room, 1)["team_bar"] == g1["team_bar"] == {"good": 6, "evil": 3, "neutral": 2}


# ---------------------------------------------------------------- pengetahuan role
def test_death_reveals_the_role_to_everyone_except_hidden_deaths():
    room, clock, tokens = start_game(seed=3)
    m = room.m
    victim = next(x.seat for x in m.players if x.seat != 1)
    viewer = next(x.seat for x in m.players if x.seat not in (1, victim))
    assert role_in(view(room, viewer), victim) is None
    m.kill(victim, ["uji"])
    assert role_in(view(room, viewer), victim) == m.p(victim).role
    hidden = next(x.seat for x in m.players if x.alive and x.seat not in (victim, viewer))
    m.kill(hidden, ["uji"], hide_role=True)                       # mis. Bayangan yang berpindah
    assert role_in(view(room, viewer), hidden) is None
    assert "Gugur" in next(p for p in view(room, viewer)["players"] if p["seat"] == hidden)["tags"]


def test_evil_team_recognises_each_other_after_night_one_only():
    room, clock, tokens = start_game(seed=4)
    m = room.m
    evil = [x.seat for x in m.players if x.faction == "evil"]
    good = next(x.seat for x in m.players if x.faction == "good")
    a, b, c = evil
    assert role_in(view(room, a), b) is None                       # malam 1: belum saling kenal
    m.night_no = 1
    morning(m)
    ga = view(room, a)
    assert role_in(ga, b) == m.p(b).role and role_in(ga, c) == m.p(c).role
    assert {al["seat"] for al in ga["me"]["allies"]} == {b, c}
    assert all(al["label"] == "Rekan Tim Jahat" for al in ga["me"]["allies"])
    gg = view(room, good)
    assert all(role_in(gg, e) is None for e in evil) and gg["me"]["allies"] == []
    neutral = next(x.seat for x in m.players if x.faction == "neutral")
    assert all(role_in(view(room, neutral), e) is None for e in evil)


def test_recruited_evil_teammate_looks_unchanged_to_the_evil_team():
    room, clock, tokens = start_game(seed=4)
    m = room.m
    a, b, c = [x.seat for x in m.players if x.faction == "evil"]
    m.night_no = 1
    morning(m)
    before = next(p for p in view(room, a)["players"] if p["seat"] == b)
    m.p(b).role, m.p(b).faction, m.p(b).votes = "Legend", "neutral", 1       # direkrut Myth secara diam-diam
    after = next(p for p in view(room, a)["players"] if p["seat"] == b)
    assert after == before and "Rekan" in after["tags"] and after["role"] not in (None, "Legend")


def test_sorcerer_night_one_divination_reaches_evil_teammates_only_in_the_morning():
    room, clock, tokens = start_game(seed=5)
    m = room.m
    sorc = m.p(role_seat(room, "Sorcerer"))
    mates = [x for x in m.players if x.faction == "evil" and x.seat != sorc.seat]
    target = next(x for x in m.players if x.faction == "good")
    submit_night(m, sorc, "sorc_divine", {"targets": [target.seat]})
    assert role_in(view(room, sorc.seat), target.seat) == target.role      # Sorcerer langsung tahu
    for mate in mates:
        assert role_in(view(room, mate.seat), target.seat) is None         # rekan baru tahu besok pagi
    morning(m)
    for mate in mates:
        assert role_in(view(room, mate.seat), target.seat) == target.role
        assert any(target.role in n["text"] for n in view(room, mate.seat)["me"]["notes"])
    outsider = next(x for x in m.players if x.faction != "evil" and x.seat != target.seat)
    assert role_in(view(room, outsider.seat), target.seat) is None


def test_divination_result_is_private_to_the_diviner():
    room, clock, tokens = start_game(seed=6)
    m = room.m
    pen = m.p(role_seat(room, "Penerawang"))
    target = next(x for x in m.players if x.faction == "evil")
    other = next(x for x in m.players if x.faction == "good" and x.seat != pen.seat)
    submit_night(m, pen, "divine", {"targets": [target.seat]})
    g = view(room, pen.seat)
    assert role_in(g, target.seat) == target.role
    assert any(target.role in n["text"] for n in g["me"]["notes"])
    assert any(target.role in e["text"] for e in g["log"] if e["kind"] == "private")
    go = view(room, other.seat)
    assert role_in(go, target.seat) is None
    assert not any(target.role in n["text"] for n in go["me"]["notes"])
    assert not any(target.role in e["text"] for e in go["log"])


def test_myth_and_legend_know_each_other_only():
    room, clock, tokens = start_game(seed=7)
    m = room.m
    myth = next((x for x in m.players if x.faction == "neutral"), None)
    myth.st["uses"]["recruit"] = 2
    myth.role, myth.faction = "Myth", "neutral"
    target = next(x for x in m.players if x.seat != myth.seat and x.role not in ("Myth", "Legend"))
    bystander = next(x for x in m.players if x.seat not in (myth.seat, target.seat))
    m.night_no = 1
    m.intents, m.instant = {}, {}
    myth.st.setdefault("uses", {})["recruit"] = 2
    submit_night(m, myth, "recruit", {"targets": [target.seat]})
    resolve_night(m)
    assert target.role == "Legend"
    assert role_in(view(room, myth.seat), target.seat) == "Legend"
    assert role_in(view(room, target.seat), myth.seat) == "Myth"
    assert role_in(view(room, bystander.seat), target.seat) is None
    labels = {a["seat"]: a["label"] for a in view(room, myth.seat)["me"]["allies"]}
    assert labels == {target.seat: "Legend-mu"}


def test_althea_and_her_host_see_each_other_and_both_get_an_attach_note():
    room, clock, tokens = start_game(seed=8)
    m = room.m
    althea = m.p(next(x.seat for x in m.players if x.faction == "neutral"))
    althea.role, althea.orig_role = "Althea", "Althea"
    althea.st = {"uses": {"attach": 1, "activate": 1}}
    host = next(x for x in m.players if x.seat != althea.seat and x.faction == "good")
    submit_night(m, althea, "attach", {"targets": [host.seat]})
    ga, gh = view(room, althea.seat), view(room, host.seat)
    assert role_in(ga, host.seat) == host.role and role_in(gh, althea.seat) == "Althea"
    assert {a["seat"]: a["label"] for a in ga["me"]["allies"]} == {host.seat: "Host Althea-mu"}
    assert {a["seat"]: a["label"] for a in gh["me"]["allies"]} == {althea.seat: "Althea yang menempel padamu"}
    assert any("Althea" in c["label"] for c in gh["me"]["chips"])
    assert any("menempel pada" in n["text"] for n in ga["me"]["notes"])
    assert any(f"Pemain {althea.seat}" in n["text"] and "Althea" in n["text"] for n in gh["me"]["notes"])
    bystander = next(x for x in m.players if x.seat not in (althea.seat, host.seat) and x.faction == "good")
    assert role_in(view(room, bystander.seat), althea.seat) is None        # Tim Baik tidak saling mengenal


def test_althea_attached_to_an_evil_host_is_visible_to_the_whole_evil_team_but_does_not_join_its_chat():
    room, clock, tokens = start_game(seed=9)
    m = room.m
    evil = [x for x in m.players if x.faction == "evil"]
    althea = next(x for x in m.players if x.faction == "neutral")
    althea.role, althea.orig_role = "Althea", "Althea"
    althea.st = {"uses": {"attach": 1, "activate": 1}}
    althea_attach(m, althea, evil[0])
    m.night_no = 1
    morning(m)
    for e in evil:
        g = view(room, e.seat)
        assert role_in(g, althea.seat) == "Althea"                          # tim host melihatnya: tidak membunuhnya tanpa sengaja
        assert any(a["seat"] == althea.seat for a in g["me"]["allies"])
        assert althea.seat in m.evil_mates[e.seat] or e.seat == evil[0].seat
    ga = view(room, althea.seat)
    assert role_in(ga, evil[1].seat) is None                                # Althea sendiri tidak otomatis mengenal tim jahat
    assert "evil" not in ga["chat_channels"]
    # roster jahat membekukan Althea sebagai sekutu: tidak masuk daftar target serangan
    m.night_no = 2
    from app.play.abilities import night_slots
    checked = 0
    for e in evil:
        for slot in night_slots(m, e):
            if slot["id"] in ("claw", "sorc_attack", "greed_attack", "dukun_attack", "release"):
                assert althea.seat not in slot["targets"], f"{e.role} bisa menyerang Althea timnya"
                checked += 1
    assert checked >= 1                                                     # Sorcerer selalu ada di komposisi


def test_althea_attached_to_the_myth_team_is_visible_to_myth_and_legend():
    room, clock, tokens = start_game(seed=9)
    m = room.m
    myth, legend, althea = m.p(1), m.p(2), m.p(3)
    myth.role = myth.orig_role = "Myth"
    legend.role = legend.orig_role = "Legend"
    legend.faction = myth.faction = "neutral"
    althea.role = althea.orig_role = "Althea"
    althea.faction = "neutral"
    althea.st = {"uses": {"attach": 1, "activate": 1}}
    m.knowledge[1][2], m.knowledge[2][1] = "Legend", "Myth"
    althea_attach(m, althea, myth)
    from app.play.abilities import althea_share
    althea_share(m, althea)
    assert role_in(view(room, legend.seat), althea.seat) == "Althea"
    assert role_in(view(room, myth.seat), althea.seat) == "Althea"


def test_everything_is_revealed_after_the_game_ends():
    room, clock, tokens = start_game(seed=10, humans=2)
    run_until(room, clock, lambda: room.status == "finished")
    for tok in tokens:
        v = views.room_view(room, tok)
        assert all(p["role"] is not None and p["hp"] is not None for p in v["game"]["players"])
        res = v["game"]["result"]
        assert res["players"] and all("role" in p for p in res["players"])
        assert res["my_result"] in ("win", "lose", "draw")
        assert "token_seats" not in json.dumps(v)
    assert views.room_view(room, tokens[0])["game"]["status_text"] == room.m.winner["headline"]


def test_result_my_result_matches_winning_seats():
    room, clock, tokens = start_game(seed=11, humans=3)
    run_until(room, clock, lambda: room.status == "finished")
    win = room.m.winner
    for tok in tokens:
        seat = room.seat_of(tok)
        res = views.room_view(room, tok)["game"]["result"]
        if win["key"] == "draw":
            assert res["my_result"] == "draw"
        else:
            assert res["my_result"] == ("win" if seat in win["winners"] else "lose")
        assert res["winning_seats"] == sorted(win["winners"])
    assert {p["seat"] for p in res["players"]} == set(range(1, 12))


def test_result_timeline_contains_only_public_events():
    room, clock, tokens = start_game(seed=12, humans=1)
    pen = room.m.p(role_seat(room, "Penerawang"))
    target = next(x for x in room.m.players if x.faction == "evil")
    submit_night(room.m, pen, "divine", {"targets": [target.seat]})
    run_until(room, clock, lambda: room.status == "finished")
    timeline = room.result_snapshot["timeline"]
    assert timeline and not any("Penerawangan:" in e["text"] or "Ramalan:" in e["text"] for e in timeline)


# ---------------------------------------------------------------- prompt, chat, catatan
def test_prompts_only_contain_abilities_of_the_viewers_own_role():
    for seed in range(1, 25):
        room, clock, tokens = start_game(seed=seed, humans=3)
        for tok in tokens:
            g = views.room_view(room, tok)["game"]
            role = g["me"]["role"]
            allowed = set(ROLE_ABS.get(role, []))
            ids = {p["id"].split("@")[0] for p in g["prompts"]}
            assert ids <= allowed, (seed, role, ids)
            assert all(p["group"] == "night" for p in g["prompts"])


def test_prompt_targets_never_include_dead_players_or_leak_roles():
    room, clock, tokens = start_game(seed=13, humans=3)
    m = room.m
    m.kill(6, ["uji"])
    for tok in tokens:
        for p in views.room_view(room, tok)["game"]["prompts"]:
            assert 6 not in p["targets"]
            assert all(isinstance(t, int) for t in p["targets"])


def test_chat_channels_are_visible_to_the_right_people_only():
    room, clock, tokens = start_game(seed=14)
    m = room.m
    m.evil_known = True
    evil = [x.seat for x in m.players if x.faction == "evil"]
    dead = next(x.seat for x in m.players if x.faction == "good")
    m.kill(dead, ["uji"])
    room._say(evil[0], "rahasia jahat", "evil")
    room._say(dead, "suara arwah", "dead")
    room._say(1 if 1 not in (dead,) else 2, "halo umum", "all")
    for seat in range(1, 12):
        texts = {c["text"] for c in views.chat_view(room, seat)}
        assert ("halo umum" in texts)
        assert ("rahasia jahat" in texts) == (m.p(seat).faction == "evil")
        assert ("suara arwah" in texts) == (not m.p(seat).alive)
    m.winner = {"key": "draw", "headline": "x", "reason": "y", "winners": []}       # permainan usai: semua terbuka
    assert all({"rahasia jahat", "suara arwah"} <= {c["text"] for c in views.chat_view(room, s)} for s in range(1, 12))


def test_private_notes_are_never_shared_between_players():
    room, clock, tokens = start_game(seed=15)
    m = room.m
    for seat in range(1, 12):
        m.note(seat, f"rahasia-{seat}", "info")
    for seat in range(1, 12):
        g = view(room, seat)
        mine = [n["text"] for n in g["me"]["notes"] if n["text"].startswith("rahasia-")]
        assert mine == [f"rahasia-{seat}"]
        logged = [e["text"] for e in g["log"] if e["text"].startswith("rahasia-")]
        assert logged == [f"rahasia-{seat}"]


def test_voting_view_reveals_ballots_only_after_the_vote_closes():
    room, clock, tokens = start_game(seed=16, humans=1)
    run_until(room, clock, lambda: room.phase == "voting")
    me = room.seat_of(tokens[0])
    other = next(x.seat for x in room.m.alive() if x.seat != me)
    room.act(tokens[0], {"type": "submit", "prompt_id": "vote", "option": "vote", "targets": [other]})
    g = views.room_view(room, tokens[0])["game"]
    assert g["voting"]["stage"] == "voting" and g["voting"]["votes"] is None and g["voting"]["skips"] is None
    assert all(p["vote_count"] is None for p in g["players"])
    assert g["voting"]["my_submitted"] is True
    run_until(room, clock, lambda: room.phase in ("vote_review", "finished"))
    if room.status == "playing":
        g = views.room_view(room, tokens[0])["game"]
        assert g["voting"]["votes"] is not None
        assert all(p["vote_count"] is not None for p in g["players"] if p["alive"])


def test_hp_of_other_players_is_hidden_until_the_game_ends():
    room, clock, tokens = start_game(seed=17, humans=2)
    seen = False
    while room.status == "playing":
        for tok in tokens:
            g = views.room_view(room, tok)["game"]
            me = g["me"]["seat"]
            assert all(p["hp"] is None for p in g["players"] if p["seat"] != me)
            seen = True
        clock.t += 5
        room.tick()
    assert seen
    assert all(p["hp"] is not None for p in views.room_view(room, tokens[0])["game"]["players"])

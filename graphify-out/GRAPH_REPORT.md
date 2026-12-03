# Graph Report - werewolf-web  (2026-12-04)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1171 nodes · 3888 edges · 39 communities (37 shown, 2 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 307 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `23380c66`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- make_match
- test_play_http.py
- Game.tsx
- navigate
- main.py
- test_play_playtest.py
- types.ts
- Room
- start_game
- test_engine.py
- ui.tsx
- engine.py
- test_play_day.py
- make_game_with
- room.py
- views.py
- evaluate_win
- morning
- Lobby.tsx
- api.py
- RoomError
- package.json
- store.py
- Manager
- test_play_history.py
- play_helpers.py
- P
- test_play_room.py
- test_play_sim.py
- bots.py
- day.py
- compilerOptions
- Match
- build-local.mjs
- core.py
- session.ts
- new_room
- t

## God Nodes (most connected - your core abstractions)
1. `make_match()` - 128 edges
2. `pad()` - 102 edges
3. `Room` - 95 edges
4. `night()` - 88 edges
5. `Match` - 75 edges
6. `start_game()` - 61 edges
7. `P` - 58 edges
8. `RoomError` - 49 edges
9. `make_game_with()` - 49 edges
10. `resolve_night()` - 40 edges

## Surprising Connections (you probably didn't know these)
- `guarded()` --uses--> `RoomError`  [INFERRED]
  backend/app/play/api.py → backend/app/play/room.py
- `Manager` --uses--> `RoomError`  [INFERRED]
  backend/app/play/api.py → backend/app/play/room.py
- `test_code_lookup_ignores_case_and_surrounding_space()` --uses--> `RoomError`  [INFERRED]
  backend/tests/test_play_manager.py → backend/app/play/room.py
- `test_server_full_returns_503_but_idle_empty_rooms_are_reclaimed()` --uses--> `RoomError`  [INFERRED]
  backend/tests/test_play_manager.py → backend/app/play/room.py
- `test_role_card_cannot_be_changed_during_the_game()` --uses--> `RoomError`  [INFERRED]
  backend/tests/test_play_playtest.py → backend/app/play/room.py

## Import Cycles
- 2-file cycle: `backend/app/play/room.py -> backend/app/play/views.py -> backend/app/play/room.py`

## Communities (39 total, 2 thin omitted)

### Community 0 - "make_match"
Cohesion: 0.09
Nodes (70): make_match(), night(), pad(), test_althea_buff_conceals_impostor_identity(), test_detect_follow_up_lists_active_players_and_reveals_one_action(), test_impostor_kill_is_optional(), test_impostor_victim_cannot_be_saved_by_victim_skill(), test_resolve_night_without_actions_is_quiet() (+62 more)

### Community 1 - "test_play_http.py"
Cohesion: 0.07
Nodes (45): card_by_name(), check(), _id(), lore(), meta(), patch_notes(), _raw(), role_cards() (+37 more)

### Community 2 - "Game.tsx"
Cohesion: 0.07
Nodes (53): ActionLog(), ActionSheet(), DockTab, GROUP, KIND_ICON, Pane(), PaneProps, STATUS_ICON (+45 more)

### Community 3 - "navigate"
Cohesion: 0.11
Nodes (41): api, leave(), App(), loadMeta(), useMeta(), fmtWhen(), History(), MatchDetail() (+33 more)

### Community 4 - "main.py"
Cohesion: 0.10
Nodes (35): public_state(), add_action(), add_vote(), api_activate_althea_buff(), api_attach_althea(), api_judge(), api_penghasut_cancel(), api_penghasut_damage() (+27 more)

### Community 5 - "test_play_playtest.py"
Cohesion: 0.08
Nodes (41): night_slots(), submit_night(), night_marks(), test_awakening_inherits_only_from_dead_good_players(), test_awakening_may_use_only_one_inherited_skill_per_night_and_others_show_locked(), test_evil_team_may_attack_each_other_only_on_night_1(), test_instant_actions_cannot_be_changed_after_use(), test_invalid_night_submissions_are_rejected() (+33 more)

### Community 6 - "types.ts"
Cohesion: 0.06
Nodes (37): ApiError, PollResult, req(), Blocks(), TeamBar(), RESULT_ICON, RESULT_LABEL, fmtAt() (+29 more)

### Community 7 - "Room"
Cohesion: 0.12
Nodes (3): revived_sentence(), Room, Seat

### Community 8 - "start_game"
Cohesion: 0.12
Nodes (38): room_view(), run_until(), start_game(), test_role_card_cannot_be_changed_during_the_game(), test_a_second_game_can_start_after_returning_to_the_lobby(), test_abort_ends_a_broken_game_as_a_draw(), test_back_to_lobby_keeps_humans_drops_bots_and_keeps_the_result(), test_cannot_rename_or_join_new_players_during_a_game() (+30 more)

### Community 9 - "test_engine.py"
Cohesion: 0.10
Nodes (26): count_alive_neutral_disruptors(), create_game(), evaluate_faction_win_conditions(), is_neutral_active(), is_neutral_disruptor(), is_neutral_passive(), mark_althea_attached(), neutral_classification() (+18 more)

### Community 10 - "ui.tsx"
Cohesion: 0.08
Nodes (31): FACTION_NAME, hp(), HUES, seatHue(), CH_LABEL, Item, HELP, InfoSheet() (+23 more)

### Community 11 - "engine.py"
Cohesion: 0.13
Nodes (26): activate_althea_buff(), activate_judge(), activate_penghasut_cancel(), activate_woman_override(), _apply_information(), attach_althea(), count_alive_neutral_active(), GameState (+18 more)

### Community 12 - "test_play_day.py"
Cohesion: 0.21
Nodes (32): althea_attach(), new_vote(), Vote, choose(), fresh(), resolve(), test_abstain_is_not_a_skip(), test_althea_gives_host_one_extra_vote_used_once() (+24 more)

### Community 13 - "make_game_with"
Cohesion: 0.21
Nodes (32): NightAction, resolve_night(), submit_night_action(), make_game_with(), test_althea_dies_with_host_even_if_host_is_revived(), test_althea_replaces_victims_first_sacrifice_then_victim_can_sacrifice_again(), test_damage_and_healing_keep_current_hp_to_one_decimal(), test_dead_thorn_reflects_its_full_pre_hit_hp_to_each_attacker() (+24 more)

### Community 14 - "room.py"
Cohesion: 0.10
Nodes (13): althea_share(), althea_share_new_legend(), myth_team_share(), death_sentence(), hp(), join_id(), action_phrase(), _collect() (+5 more)

### Community 15 - "views.py"
Cohesion: 0.12
Nodes (25): fl(), init_status(), shown_role(), build_result(), chat_view(), _chips(), _faction_of(), _finish_prompt() (+17 more)

### Community 16 - "evaluate_win"
Cohesion: 0.15
Nodes (25): evaluate_win(), test_a_dead_trait_that_killed_still_shares_the_evil_victory_unless_voted_out(), test_a_killed_trait_still_blocks_a_good_victory_until_eliminated_and_then_does_not_win(), test_a_trait_that_has_killed_wins_with_evil_without_blocking_or_being_counted(), test_a_trait_that_has_not_killed_counts_as_active_neutral_and_does_not_help_evil(), test_a_trait_that_never_killed_still_shares_a_good_victory(), trait_match(), kill() (+17 more)

### Community 17 - "morning"
Cohesion: 0.13
Nodes (11): _consume(), impostor_kill(), impostor_targets(), log_votes(), resolve_vote(), special(), tally(), morning() (+3 more)

### Community 18 - "Lobby.tsx"
Cohesion: 0.10
Nodes (26): copyText(), CH_NAME, EMOJI, send(), join(), FAC_TABS, Lobby(), copy() (+18 more)

### Community 19 - "api.py"
Cohesion: 0.16
Nodes (15): act(), body_of(), _clock(), create_room(), fail(), get_lore(), get_meta(), get_room() (+7 more)

### Community 20 - "RoomError"
Cohesion: 0.13
Nodes (5): as_int(), as_list(), RoomError, auto_act(), test_garbage_requests_only_ever_raise_room_error()

### Community 21 - "package.json"
Cohesion: 0.09
Nodes (25): dependencies, react@^19.2.0, react-dom@^19.2.0, devDependencies, @types/react@^19.2.0, @types/react-dom@^19.2.0, typescript@^5.9.0, vite@^7.0.0 (+17 more)

### Community 22 - "store.py"
Cohesion: 0.09
Nodes (5): spa(), default_store(), reset_default_store(), _fresh_history_db(), wipe()

### Community 23 - "Manager"
Cohesion: 0.16
Nodes (9): Manager, slots_view(), FakeClock, run_game(), test_a_failing_history_store_never_breaks_the_game(), test_a_player_who_left_mid_game_is_not_recorded(), test_manager_records_finished_games_only_for_players_with_a_client_id(), test_rooms_without_any_client_id_leave_no_history() (+1 more)

### Community 24 - "test_play_history.py"
Cohesion: 0.20
Nodes (10): clean_client(), Store, expected_result(), finished_room(), test_clean_client_accepts_only_safe_ascii_ids(), test_history_persists_in_a_file_and_creates_missing_folders(), test_list_limit_is_bounded(), test_old_matches_are_pruned_with_their_participants() (+2 more)

### Community 25 - "play_helpers.py"
Cohesion: 0.13
Nodes (8): assert_noninterference(), diff_paths(), entitled(), hidden_pairs(), swapped_twin(), _weight(), test_bot_night_actions_are_always_accepted_by_the_server(), test_bots_never_use_information_they_are_not_entitled_to()

### Community 26 - "P"
Cohesion: 0.20
Nodes (15): ability_slot(), allies_of(), althea_activate(), armed(), attack_targets(), expose_spy(), known_althea(), recruit_available() (+7 more)

### Community 27 - "test_play_room.py"
Cohesion: 0.15
Nodes (18): clean_name(), lobby(), observe(), test_a_day_with_deaths_resets_the_quiet_counter(), test_connection_state_uses_last_seen_time(), test_every_night_has_a_soul_stage_even_without_a_soulweaver(), test_fill_and_clear_bots(), test_first_player_is_host_and_seats_fill_in_order() (+10 more)

### Community 28 - "test_play_sim.py"
Cohesion: 0.18
Nodes (11): assert_view_safe(), check_invariants(), expected_role(), play(), test_five_humans_each_see_only_their_own_secrets_every_phase(), each(), test_games_with_idle_humans_always_finish_and_keep_invariants(), test_human_who_never_acts_still_gets_a_valid_result() (+3 more)

### Community 29 - "bots.py"
Cohesion: 0.32
Nodes (11): chat_line(), _faction(), _hostile(), impostor_choice(), known_roles(), night_choices(), _pick(), soul_choice() (+3 more)

### Community 30 - "day.py"
Cohesion: 0.21
Nodes (10): all_voted(), day_uses(), fill_abstain(), info_prompts(), _opt(), submit_vote(), vote_block_reason(), vote_prompts() (+2 more)

### Community 31 - "compilerOptions"
Cohesion: 0.13
Nodes (14): compilerOptions, isolatedModules, jsx, lib, module, moduleResolution, noEmit, noFallthroughCasesInSwitch (+6 more)

### Community 32 - "Match"
Cohesion: 0.22
Nodes (3): inherit_from(), Match, submit_info()

### Community 33 - "build-local.mjs"
Cohesion: 0.17
Nodes (6): dist, esbuild, html, pub, require, root

### Community 34 - "core.py"
Cohesion: 0.22
Nodes (4): evil_ally(), _members(), _result(), Role

### Community 35 - "session.ts"
Cohesion: 0.24
Nodes (8): EXT, found, locate(), playCue(), empty(), load(), save(), Store

### Community 36 - "new_room"
Cohesion: 0.22
Nodes (9): new_room(), start_role(), test_role_card_is_only_visible_to_its_owner_and_validated(), test_role_card_keeps_the_composition_valid_and_never_replaces_mandatory_roles(), test_role_card_raises_the_chance_of_getting_that_role_to_about_ninety_percent_and_stays_private(), test_the_intro_phase_shows_roles_before_night_one(), test_trait_survivor_acquaintance_is_written_to_the_timeline_when_a_room_starts(), test_initial_attributes_come_from_the_role_catalog() (+1 more)

## Knowledge Gaps
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Room` connect `Room` to `Match`, `new_room`, `test_play_playtest.py`, `start_game`, `room.py`, `views.py`, `api.py`, `RoomError`, `Manager`, `test_play_history.py`, `play_helpers.py`, `P`, `test_play_room.py`, `test_play_sim.py`, `day.py`?**
  _High betweenness centrality (0.085) - this node is a cross-community bridge._
- **Are the 29 inferred relationships involving `Room` (e.g. with `Manager` and `Match`) actually correct?**
  _`Room` has 29 INFERRED edges - model-reasoned connections that need verification._
- **Should `make_match` be split into smaller, more focused modules?**
  _Cohesion score 0.09329877823028508 - nodes in this community are weakly interconnected._
- **Why does `RoomError` connect `RoomError` to `test_play_http.py`, `new_room`, `test_play_playtest.py`, `Room`, `start_game`, `room.py`, `views.py`, `api.py`, `Manager`, `play_helpers.py`, `test_play_room.py`, `test_play_sim.py`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `night()` (e.g. with `Match` and `.p()`) actually correct?**
  _`night()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_play_http.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06599597585513078 - nodes in this community are weakly interconnected._
- **Why does `Match` connect `Match` to `make_match`, `core.py`, `test_play_playtest.py`, `Room`, `test_play_day.py`, `room.py`, `evaluate_win`, `morning`, `RoomError`, `play_helpers.py`, `P`, `bots.py`, `day.py`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
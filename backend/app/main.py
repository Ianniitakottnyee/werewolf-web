from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .models import (
    ActionRequest, RandomGameRequest, ResolvePostVoteRequest,
    SimulationRequest, VoteRequest, JudgeRequest, OverrideRequest, PenghasutCancelRequest,
    PenghasutDamageRequest, AltheaAttachRequest, AltheaActivateRequest,
)
from .roles import public_role_catalog
from .skill_catalog import public_skill_catalog
from .engine import (
    NightAction, create_game, public_state, random_composition,
    resolve_night, resolve_post_voting, resolve_voting,
    submit_night_action, submit_vote, activate_judge, activate_woman_override, activate_penghasut_cancel,
    submit_penghasut_damage, attach_althea, activate_althea_buff, private_state,
)

app = FastAPI(title="Werewolf Simulation Lab API", version="0.14.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Mode bermain (multiplayer + bot) dipasang sebagai sub-aplikasi; lihat app/play/.
from .play.api import play_app
app.mount("/api/play", play_app)

# In-memory game store for this development milestone. Persistence comes later.
GAMES = {}

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "werewolf-simulation-lab", "version": "0.14.0"}

@app.get("/api/roles")
def roles():
    return {"count": 30, "roles": public_role_catalog()}

@app.get("/api/skills")
def skills():
    return public_skill_catalog()

@app.post("/api/game/random")
def random_game(request: RandomGameRequest):
    role_names, seed = random_composition(request.seed)
    game = create_game(role_names, seed)
    GAMES[seed] = game
    return {
        "message": "Komposisi acak valid: 11 pemain (6 baik, 3 jahat, 2 netral).",
        "seed": seed,
        "composition": role_names,
        "state": public_state(game),
    }

@app.post("/api/game/preview")
def preview_game(request: SimulationRequest):
    try:
        game = create_game(request.config.roles, request.config.seed)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    GAMES[game.seed] = game
    return {"message": "Komposisi valid.", "seed": game.seed, "state": public_state(game)}

@app.get("/api/game/{seed}/private/{player_id}")
def get_private_game_state(seed: int, player_id: int):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        return private_state(game, player_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

@app.get("/api/game/{seed}")
def get_game(seed: int):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan pada sesi server ini.")
    return public_state(game)

@app.post("/api/game/{seed}/actions")
def add_action(seed: int, request: ActionRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        submit_night_action(game, NightAction(**request.model_dump()))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"queued": True, "action_count": len(game.pending_actions)}

@app.post("/api/game/{seed}/resolve-night")
def api_resolve_night(seed: int):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        result = resolve_night(game)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"result": result, "state": public_state(game)}

@app.post("/api/game/{seed}/votes")
def add_vote(seed: int, request: VoteRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        submit_vote(game, request.voter_id, request.target_id, request.choice, request.use_althea_vote)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"submitted": True, "vote_count": len(game.pending_votes)}


@app.post("/api/game/{seed}/judge")
def api_judge(seed: int, request: JudgeRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        result = activate_judge(game, request.judge_id, request.candidate_ids)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result

@app.post("/api/game/{seed}/woman-override")
def api_woman_override(seed: int, request: OverrideRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        activate_woman_override(game, request.woman_id, request.target_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"activated": True, "target_id": request.target_id}

@app.post("/api/game/{seed}/penghasut-cancel")
def api_penghasut_cancel(seed: int, request: PenghasutCancelRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        activate_penghasut_cancel(game, request.penghasut_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"activated": True, "skill_consumed": True}

@app.post("/api/game/{seed}/resolve-voting")
def api_resolve_voting(seed: int):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        result = resolve_voting(game)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"result": result, "state": public_state(game)}

@app.post("/api/game/{seed}/post-voting")
def api_post_voting(seed: int, request: ResolvePostVoteRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        result = resolve_post_voting(game, request.impostor_target_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"result": result, "state": public_state(game)}


@app.post("/api/game/{seed}/penghasut-damage")
def api_penghasut_damage(seed: int, request: PenghasutDamageRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        damage = submit_penghasut_damage(game, request.penghasut_id, request.target_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"queued": True, "damage": damage, "target_id": request.target_id}


@app.post("/api/game/{seed}/althea/attach")
def api_attach_althea(seed: int, request: AltheaAttachRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        attach_althea(game, request.althea_id, request.host_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"attached": True, "host_id": request.host_id}


@app.post("/api/game/{seed}/althea/activate-buff")
def api_activate_althea_buff(seed: int, request: AltheaActivateRequest):
    game = GAMES.get(seed)
    if game is None:
        raise HTTPException(status_code=404, detail="Game tidak ditemukan.")
    try:
        activate_althea_buff(game, request.althea_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"activated": True}

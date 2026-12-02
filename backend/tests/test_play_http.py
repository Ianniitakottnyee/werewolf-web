"""API HTTP mode bermain, diuji lewat server uvicorn sungguhan (httpx/TestClient tidak tersedia di semua lingkungan)."""
import json
import random
import re
import socket
import threading
import time
import urllib.error
import urllib.request

import pytest
import uvicorn

from app.play import api, asgi
from app.play.api import Manager

SCALE = 120.0                                    # khusus tes game penuh: jam permainan 120x lebih cepat


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    """Server uvicorn sungguhan dengan jam NYATA (tes lobby/long-poll bergantung pada waktu sebenarnya)."""
    dist = tmp_path_factory.mktemp("dist")
    (dist / "index.html").write_text("<!doctype html><title>spa</title><div id=root></div>", encoding="utf-8")
    (dist / "app.js").write_text("console.log('hi')", encoding="utf-8")
    old_mgr, old_dist = api.MGR, asgi.DIST
    api.MGR = Manager()
    asgi.DIST = dist
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = uvicorn.Server(uvicorn.Config(asgi.app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    assert srv.started, "server uji tidak mau start"
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    thread.join(10)
    api.MGR, asgi.DIST = old_mgr, old_dist


@pytest.fixture()
def fast(server):
    """Selama satu tes, ganti manager dengan yang jam permainannya SCALE kali lebih cepat (game penuh selesai dalam detik)."""
    t0 = time.time()
    real = api.MGR
    api.MGR = Manager(clock=lambda: t0 + (time.time() - t0) * SCALE)
    yield server
    scaled, api.MGR = api.MGR, real
    if scaled.task is not None and not scaled.task.done():
        scaled.task.get_loop().call_soon_threadsafe(scaled.task.cancel)


def call(base, method, path, body=None, raw=None, headers=None, timeout=40):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(base + path, method=method, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = r.read()
            return r.status, payload, {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        return e.code, e.read(), {k.lower(): v for k, v in e.headers.items()}


def jcall(base, method, path, body=None, **kw):
    status, payload, headers = call(base, method, path, body, **kw)
    return status, json.loads(payload or b"{}"), headers


def new_room(base, name="Andi"):
    status, data, _ = jcall(base, "POST", "/api/play/rooms", {"name": name})
    assert status == 201
    return data["code"], data["token"]


def view(base, code, token, **params):
    q = "&".join([f"token={token}"] + [f"{k}={v}" for k, v in params.items()])
    status, data, _ = jcall(base, "GET", f"/api/play/rooms/{code}?{q}")
    assert status == 200, data
    return data


def act(base, code, token, **body):
    return jcall(base, "POST", f"/api/play/rooms/{code}/act", {"token": token, **body})


# ---------------------------------------------------------------- dasar
def test_health_and_meta(server):
    status, data, _ = jcall(server, "GET", "/api/play/health")
    assert status == 200 and data["status"] == "ok"
    status, meta, headers = jcall(server, "GET", "/api/play/meta")
    assert status == 200 and len(meta["roles"]) == 30 and len(meta["timer_presets"]) == 3
    assert {"win_good", "win_evil", "cycle", "voting"} <= set(meta["rules"])
    assert all(r["name"] and r["skills"] and r["faction"] in ("good", "evil", "neutral") for r in meta["roles"])
    assert all(r["win_condition"] for r in meta["roles"] if r["faction"] == "neutral")
    assert "max-age" in headers["cache-control"]


def test_create_and_join_flow(server):
    code, t1 = new_room(server)
    assert re.fullmatch(r"[A-HJ-NP-Z2-9]{5}", code)
    v = view(server, code, t1)
    assert v["status"] == "lobby" and v["me"]["seat"] == 1 and v["me"]["is_host"] and len(v["slots"]) == 11
    status, data, _ = jcall(server, "POST", f"/api/play/rooms/{code.lower()}/join", {"name": "Budi", "avatar": "🦊"})
    assert status == 200 and data["seat"] == 2
    t2 = data["token"]
    again = jcall(server, "POST", f"/api/play/rooms/{code}/join", {"name": "Budi2", "token": t2})[1]
    assert again["seat"] == 2 and again["token"] == t2
    anon = jcall(server, "GET", f"/api/play/rooms/{code}")[1]
    assert anon["me"]["seat"] is None and [s["name"] for s in anon["slots"][:2]] == ["Andi", "Budi2"]
    assert t1 not in json.dumps(anon) and t2 not in json.dumps(anon)


def test_errors_are_json_without_stack_traces(server):
    code, t1 = new_room(server)
    for method, path, kw, expect in [
        ("GET", "/api/play/rooms/ZZZZZ", {}, 404),
        ("POST", "/api/play/rooms/ZZZZZ/join", {"body": {"name": "x"}}, 404),
        ("POST", "/api/play/rooms", {"raw": b"{bukan json"}, 400),
        ("POST", "/api/play/rooms", {"raw": b"[1,2]"}, 400),
        ("POST", f"/api/play/rooms/{code}/act", {"body": {"token": "salah", "type": "start"}}, 401),
        ("POST", f"/api/play/rooms/{code}/act", {"body": {"type": "start"}}, 401),
        ("POST", f"/api/play/rooms/{code}/act", {"body": {"token": t1, "type": "start"}}, 400),      # slot belum penuh
        ("POST", f"/api/play/rooms/{code}/act", {"body": {"token": t1, "type": "tidak-ada"}}, 400),
        ("POST", f"/api/play/rooms/{code}/act", {"body": {"token": t1, "type": "kick", "seat": [1]}}, 400),
        ("POST", f"/api/play/rooms/{code}/act", {"body": {"token": t1, "type": "submit", "flags": 5}}, 400),
        ("GET", f"/api/play/rooms/{code}?since=abc", {}, 400),
    ]:
        status, data, _ = jcall(server, method, path, **kw)
        assert status == expect, (method, path, status, data)
        assert data["ok"] is False and isinstance(data["error"], str) and "Traceback" not in json.dumps(data)
    t2 = jcall(server, "POST", f"/api/play/rooms/{code}/join", {"name": "Budi"})[1]["token"]
    status, data, _ = act(server, code, t2, type="start")
    assert status == 403 and data["ok"] is False                                              # bukan host


def test_cors_headers_allow_any_origin(server):
    status, _, headers = call(server, "OPTIONS", "/api/play/rooms", headers={
        "Origin": "http://contoh.test", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
    assert status == 200 and headers["access-control-allow-origin"] == "*"
    status, _, headers = call(server, "GET", "/api/play/health", headers={"Origin": "http://contoh.test"})
    assert headers["access-control-allow-origin"] == "*"
    assert call(server, "GET", "/api/play/health")[2]["cache-control"] == "no-store"


# ---------------------------------------------------------------- long-poll
def test_long_poll_waits_then_reports_unchanged(server):
    code, t1 = new_room(server)
    v = view(server, code, t1)
    start = time.monotonic()
    status, data, _ = jcall(server, "GET", f"/api/play/rooms/{code}?token={t1}&since={v['version']}&wait=1")
    elapsed = time.monotonic() - start
    assert status == 200 and data == {"unchanged": True, "version": v["version"]} and 0.8 <= elapsed < 3


def test_long_poll_wakes_up_on_change(server):
    code, t1 = new_room(server)
    t2 = jcall(server, "POST", f"/api/play/rooms/{code}/join", {"name": "Budi"})[1]["token"]
    v = view(server, code, t1)
    since = v["version"]
    threading.Timer(0.4, lambda: act(server, code, t2, type="rename", name="Budi Baru")).start()
    start = time.monotonic()
    data = view(server, code, t1, since=since, wait=10)
    assert time.monotonic() - start < 4 and data["version"] > since
    assert data["slots"][1]["name"] == "Budi Baru"


def test_wait_is_capped(server):
    code, t1 = new_room(server)
    v = view(server, code, t1)
    start = time.monotonic()
    status, data, _ = jcall(server, "GET", f"/api/play/rooms/{code}?token={t1}&since={v['version']}&wait=-5")
    assert status == 200 and data.get("unchanged") and time.monotonic() - start < 1.5


# ---------------------------------------------------------------- file statis
def test_frontend_files_and_spa_fallback(server):
    status, body, headers = call(server, "GET", "/")
    assert status == 200 and b"<title>spa</title>" in body and headers["cache-control"] == "no-cache"
    status, body, headers = call(server, "GET", "/app.js")
    assert status == 200 and b"console.log" in body and "javascript" in headers["content-type"]
    status, body, _ = call(server, "GET", "/halaman/tidak/ada")
    assert status == 200 and b"<title>spa</title>" in body
    for evil in ("/..%2f..%2f..%2fetc%2fpasswd", "/%2e%2e/%2e%2e/etc/passwd", "/../../../../etc/passwd"):
        status, body, _ = call(server, "GET", evil)
        assert b"root:" not in body, evil


# ---------------------------------------------------------------- satu game penuh lewat HTTP
def _play_http(server, code, tokens, rng, deadline):
    """Mainkan sebagai klien sungguhan: ambil view, kirim aksi untuk prompt terbuka, ulangi sampai selesai."""
    since = {t: 0 for t in tokens}
    last = {}
    while time.monotonic() < deadline:
        done = True
        for tok in tokens:
            status, data, _ = jcall(server, "GET", f"/api/play/rooms/{code}?token={tok}&since={since[tok]}&wait=0.4")
            assert status == 200
            if data.get("unchanged"):
                done = done and last.get(tok, {}).get("status") == "finished"
                continue
            since[tok] = data["version"]
            last[tok] = data
            blob = json.dumps(data)
            assert all(t not in blob for t in tokens), "token bocor di view"
            g = data.get("game")
            if data["status"] == "playing" and g:
                assert all(p["hp"] is None for p in g["players"] if p["seat"] != data["me"]["seat"]), "HP lawan bocor"
                for p in g["prompts"]:
                    if p["status"] != "open":
                        continue
                    body = {"type": "submit", "prompt_id": p["id"]}
                    if p["kind"] == "pick" and p["targets"]:
                        body["targets"] = rng.sample(p["targets"], min(max(1, p["min"]), len(p["targets"])))
                    elif p["kind"] == "confirm":
                        body["skip"] = p["group"] == "night" and rng.random() < 0.5
                    elif p["kind"] in ("choice", "vote"):
                        opts = [o for o in p["options"] if not o.get("disabled")]
                        if not opts:
                            continue
                        o = rng.choice(opts)
                        body["option"] = o["value"]
                        if o.get("needs_target") and p["targets"]:
                            body["targets"] = [rng.choice(p["targets"])]
                    else:
                        continue
                    status, res, _ = act(server, code, tok, **body)
                    assert status in (200, 400), res
            done = done and data["status"] == "finished"
        if done:
            return last
    raise AssertionError("game lewat HTTP tidak selesai tepat waktu")


def test_full_game_over_http_then_back_to_lobby_and_second_game(fast):
    server = fast
    code, host = new_room(server, "Andi")
    guest = jcall(server, "POST", f"/api/play/rooms/{code}/join", {"name": "Budi"})[1]["token"]
    rng = random.Random(5)
    status, res, _ = act(server, code, host, type="bots_fill")
    assert status == 200 and res["ok"]
    status, res, _ = act(server, code, host, type="settings", timer_preset="cepat")
    assert status == 200
    status, res, _ = act(server, code, host, type="start")
    assert status == 200 and res["view"]["status"] == "playing"
    mine = res["view"]["game"]["me"]
    assert mine["role"] and res["view"]["game"]["players"][0]["role"] in (None, mine["role"])

    last = _play_http(server, code, [host, guest], rng, time.monotonic() + 120)
    for tok in (host, guest):
        g = last[tok]["game"]
        assert last[tok]["status"] == "finished" and g["result"]["my_result"] in ("win", "lose", "draw")
        assert len(g["result"]["players"]) == 11 and all(p["role"] for p in g["players"])
        assert g["result"]["headline"] and g["result"]["timeline"]

    status, res, _ = act(server, code, guest, type="back_to_lobby")
    assert status == 200 and res["view"]["status"] == "lobby"
    v = res["view"]
    assert v["last_result"]["my_result"] in ("win", "lose", "draw") and [s["kind"] for s in v["slots"]].count("bot") == 0
    assert [s["kind"] for s in v["slots"]].count("human") == 2

    assert act(server, code, host, type="bots_fill")[0] == 200
    status, res, _ = act(server, code, host, type="start")
    assert status == 200 and res["view"]["status"] == "playing"
    last = _play_http(server, code, [host, guest], rng, time.monotonic() + 120)
    assert all(last[t]["status"] == "finished" for t in (host, guest))


def test_history_and_lore_endpoints_over_http(fast):
    server = fast
    cid, other = "client-http-0001", "client-http-0002"
    status, data, _ = jcall(server, "POST", "/api/play/rooms", {"name": "Andi", "client": cid})
    assert status == 201
    code, host = data["code"], data["token"]
    assert jcall(server, "GET", f"/api/play/history?client={cid}")[1] == {"matches": []}
    assert act(server, code, host, type="bots_fill")[0] == 200
    assert act(server, code, host, type="settings", timer_preset="cepat")[0] == 200
    assert act(server, code, host, type="start")[0] == 200
    last = _play_http(server, code, [host], random.Random(11), time.monotonic() + 120)
    assert last[host]["status"] == "finished"

    status, res, headers = jcall(server, "GET", f"/api/play/history?client={cid}")
    assert status == 200 and len(res["matches"]) == 1 and headers["cache-control"] == "no-store"
    row = res["matches"][0]
    assert row["my_seat"] == 1 and row["my_name"] == "Andi" and row["my_result"] in ("win", "lose", "draw") and row["headline"]
    assert row["my_result"] == last[host]["game"]["result"]["my_result"]
    status, snap, _ = jcall(server, "GET", f"/api/play/history/{row['id']}?client={cid}")
    assert status == 200 and snap["my_seat"] == 1 and len(snap["players"]) == 11 and snap["chronicle"] and snap["timeline"]
    assert host not in json.dumps(snap) and "token_seats" not in snap

    assert jcall(server, "GET", f"/api/play/history/{row['id']}?client={other}")[0] == 404          # bukan peserta
    assert jcall(server, "GET", f"/api/play/history/{row['id']}")[0] == 404                          # tanpa id perangkat
    assert jcall(server, "GET", f"/api/play/history/abc?client={cid}")[0] == 404
    assert jcall(server, "GET", f"/api/play/history/999999?client={cid}")[0] == 404
    assert jcall(server, "GET", f"/api/play/history?client={other}")[1] == {"matches": []}
    assert jcall(server, "GET", "/api/play/history?client=salah!")[1] == {"matches": []}
    assert jcall(server, "GET", f"/api/play/history?client={cid}&limit=x")[0] == 400

    status, lore, headers = jcall(server, "GET", "/api/play/lore")
    assert status == 200 and len(lore["roles"]) == 30 and lore["story"] and "max-age" in headers["cache-control"]
    status, meta, _ = jcall(server, "GET", "/api/play/meta")
    assert meta["patch_notes"]["entries"] and meta["patch_notes"]["entries"][0]["before"]

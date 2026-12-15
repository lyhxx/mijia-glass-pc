"""QR 登录状态机测试（mock mijiaAPI + fake clock；不访问真实小米接口）。"""
from __future__ import annotations

import json
import logging
import threading
import time

import pytest
import requests
from fastapi.testclient import TestClient
from mijiaAPI import LoginError

from app.errors import ApiError
from tests.helpers import (
    FakeApiState,
    FakeClock,
    FakeSpecClient,
    all_specs,
    build_service,
    wait_until,
    write_auth,
)

SECRET = "SECRET-LOGIN-TOKEN-A"


def qr_payload(ident: str, secret: str = SECRET) -> dict:
    return {
        "id": ident,
        "loginUrl": f"https://example.invalid/loginUrl?token={secret}",
        "lp": f"https://example.invalid/longpoll?token={secret}",
        "qr": f"https://example.invalid/qr.png?token={secret}",
        "_secret_marker": secret,
    }


def make_qr_env(tmp_path, *, queue=None, gate_ids=(), with_auth=False, available=True, clock=None):
    data_dir = tmp_path / "data"
    if with_auth:
        write_auth(data_dir / "auth.json", nickname="旧账号", userId="111")
    state = FakeApiState()
    state.available = available
    state.qr_queue = [dict(item) for item in (queue or [])]
    gates: dict[str, threading.Event] = {}
    for ident in gate_ids:
        event = threading.Event()
        gates[ident] = event
        state.qr_gates[ident] = event
    app, service = build_service(
        tmp_path, state=state, specs=FakeSpecClient(all_specs()), clock=clock or FakeClock(1000.0),
    )
    return app, service, state, gates


def staging_gone(tmp_path, sid: str) -> bool:
    return not (tmp_path / "data" / "qr-staging" / sid).exists()


def test_qr_start_waiting_full_svg_and_repeat_returns_same_session(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    clock = FakeClock(1000.0)
    app, service, state, gates = make_qr_env(tmp_path, queue=[qr_payload("a")], gate_ids=["a"], clock=clock)
    try:
        with TestClient(app) as client:
            response = client.post("/api/auth/qr", json={})
            assert response.status_code == 200
            body = response.json()
            assert set(body) == {"sessionId", "status", "qrSvg", "message", "expiresInSeconds"}
            assert isinstance(body["sessionId"], str) and body["sessionId"]
            assert body["status"] == "waiting" and body["message"] == "请使用米家 App 扫描二维码"
            assert body["expiresInSeconds"] == 120 and isinstance(body["expiresInSeconds"], int)
            assert wait_until(lambda: "a" in state.qr_complete_calls, timeout=3.0), "后台线程应开始长轮询"
            assert state.qr_calls == 1 and state.qr_complete_calls == ["a"]
            assert body["sessionId"] not in ("a", "a" * 32) and len(body["sessionId"]) >= 16

            svg = body["qrSvg"]
            assert isinstance(svg, str) and len(svg) > 500
            assert "<svg" in svg and svg.rstrip().endswith("</svg>")
            assert svg.lstrip().startswith("<?xml") or svg.lstrip().startswith("<svg")
            assert 'xmlns="http://www.w3.org/2000/svg"' in svg
            assert "<path" in svg and "white" in svg
            assert svg.count("<svg") == 1
            # QR 的原始 loginUrl 只被编码进图形，不能作为明文出现在响应里
            assert SECRET not in response.text and "loginUrl" not in response.text
            assert "longpoll" not in response.text

            # 轮询返回 waiting（只有 status/message 两个字段）
            poll = client.get(f"/api/auth/qr/{body['sessionId']}")
            assert poll.status_code == 200 and poll.json() == {"status": "waiting", "message": "请使用米家 App 扫描二维码"}

            # 重复 POST：同一时间只保留一个 waiting 会话，返回同一会话，不重新请求二维码
            repeat = client.post("/api/auth/qr", json={})
            assert repeat.status_code == 200
            again = repeat.json()
            assert again["sessionId"] == body["sessionId"]
            assert again["status"] == "waiting" and again["qrSvg"] == svg
            assert again["expiresInSeconds"] == 120
            assert state.qr_calls == 1

            clock.advance(5)
            later = client.post("/api/auth/qr", json={}).json()
            assert later["sessionId"] == body["sessionId"] and later["expiresInSeconds"] == 115
            assert state.qr_calls == 1
            assert state.qr_complete_calls == ["a"]
            assert SECRET not in caplog.text
    finally:
        gates["a"].set()
        wait_until(lambda: "a" in state.qr_completed_calls)
        wait_until(lambda: staging_gone(tmp_path, body.get("sessionId", "a")))


def test_qr_unknown_session_returns_404(tmp_path):
    app, service, state, gates = make_qr_env(tmp_path)
    with TestClient(app) as client:
        response = client.get("/api/auth/qr/does-not-exist")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QR_SESSION_NOT_FOUND"
        assert response.json()["error"]["message"]
        assert response.headers["content-type"].startswith("application/json")


def test_qr_success_commits_auth_switches_real_and_clears_cache(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    app, service, state, gates = make_qr_env(tmp_path, queue=[qr_payload("a")], gate_ids=["a"])
    data_dir = tmp_path / "data"
    auth_path = data_dir / "auth.json"
    with TestClient(app) as client:
        started = client.post("/api/auth/qr", json={}).json()
        sid = started["sessionId"]
        assert client.get(f"/api/auth/qr/{sid}").json()["status"] == "waiting"
        # 人为放一个旧缓存：成功后必须被清掉
        service._snapshot_cache = {"at": 1.0, "snapshot": {"stale": True}}
        service._device_specs = {"stale": object()}

        gates["a"].set()
        assert wait_until(lambda: service.status()["mode"] == "real", timeout=5.0), "QR 成功后应切到 real"
        assert wait_until(lambda: "a" in state.qr_completed_calls, timeout=5.0)
        assert wait_until(lambda: staging_gone(tmp_path, sid), timeout=5.0)

        poll = client.get(f"/api/auth/qr/{sid}").json()
        assert poll == {"status": "authenticated", "message": "登录成功"}
        status = client.get("/api/status").json()
        assert status["mode"] == "real" and status["authenticated"] is True
        assert status["account"] == {"nickname": "用户a", "userId": "user-a"}
        assert service._snapshot_cache is None and service._device_specs == {}

        # auth.json 已原子落盘（mijiaAPI 自己写入 staging，再由服务提交）
        assert auth_path.exists()
        saved = json.loads(auth_path.read_text(encoding="utf-8"))
        assert saved["userId"] == "user-a" and saved["nickname"] == "用户a"
        assert {"ua", "ssecurity", "userId", "cUserId", "serviceToken"} <= set(saved)
        assert list(data_dir.rglob("auth.json")) == [auth_path], "staging 目录不能残留 auth.json"
        assert state.created[-1]["path"] == str(auth_path), "主服务应切到读取新 auth.json 的新 api 实例"
        assert any(item["staging"] for item in state.created), "长轮询应在 staging api 实例上进行"

        # 紧随其后的 snapshot?refresh=true 使用新实例/新凭据
        snapshot = client.get("/api/snapshot?refresh=true")
        assert snapshot.status_code == 200 and snapshot.json()["mode"] == "real"
        assert snapshot.json()["summary"]["deviceCount"] == 8
        # 响应/日志里不能出现 loginUrl / token
        assert SECRET not in snapshot.text and SECRET not in caplog.text
        assert "loginUrl" not in caplog.text


@pytest.mark.parametrize(
    "error, expected_word",
    [
        (LoginError(-1, "network failure at https://example.invalid/lp?token=" + SECRET), "登录失败"),
        (requests.ConnectionError("https://example.invalid/lp?token=" + SECRET), "登录失败"),
        (RuntimeError("unexpected " + SECRET), "登录失败"),
        (LoginError(-1, "超时，请重试"), "超时"),
    ],
)
def test_qr_worker_failure_marks_failed_and_keeps_mode(tmp_path, caplog, error, expected_word):
    caplog.set_level(logging.DEBUG)
    app, service, state, gates = make_qr_env(tmp_path, queue=[qr_payload("bad")], gate_ids=["bad"])
    state.qr_errors["bad"] = error
    auth_path = tmp_path / "data" / "auth.json"
    with TestClient(app) as client:
        sid = client.post("/api/auth/qr", json={}).json()["sessionId"]
        gates["bad"].set()
        assert wait_until(lambda: "bad" in state.qr_complete_calls, timeout=3.0)
        poll = None
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            poll = client.get(f"/api/auth/qr/{sid}").json()
            if poll["status"] != "waiting":
                break
            time.sleep(0.01)
        assert poll is not None and poll["status"] == "failed", poll
        assert expected_word in poll["message"] and poll["message"]
        assert SECRET not in json.dumps(poll, ensure_ascii=False)
        assert SECRET not in caplog.text
        assert client.get("/api/status").json()["mode"] == "welcome"
        assert not auth_path.exists()
        assert list((tmp_path / "data").rglob("auth.json")) == []


def test_qr_expiry_and_late_success_do_not_affect_current_mode(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    clock = FakeClock(1000.0)
    app, service, state, gates = make_qr_env(
        tmp_path, queue=[qr_payload("late"), qr_payload("fresh")], gate_ids=["late", "fresh"], clock=clock,
    )
    data_dir = tmp_path / "data"
    auth_path = data_dir / "auth.json"
    with TestClient(app) as client:
        late = client.post("/api/auth/qr", json={}).json()
        late_sid = late["sessionId"]
        assert late["status"] == "waiting" and late["expiresInSeconds"] == 120
        clock.advance(120)  # 恰好 120 秒 -> 过期
        poll = client.get(f"/api/auth/qr/{late_sid}").json()
        assert poll["status"] == "expired" and poll["message"] == "二维码已过期，请重新获取"

        # 过期后后台线程才成功：不得写 auth、不得切模式、会话仍为 expired
        gates["late"].set()
        assert wait_until(lambda: "late" in state.qr_completed_calls, timeout=5.0)
        assert wait_until(lambda: staging_gone(tmp_path, late_sid), timeout=5.0)
        time.sleep(0.05)
        assert client.get(f"/api/auth/qr/{late_sid}").json()["status"] == "expired"
        assert client.get("/api/status").json()["mode"] == "welcome"
        assert not auth_path.exists()
        assert SECRET not in caplog.text

        # 过期后会话不再是 waiting：重新 POST 得到新会话（旧会话被替换）
        fresh = client.post("/api/auth/qr", json={}).json()
        assert fresh["status"] == "waiting" and fresh["sessionId"] != late_sid
        assert state.qr_calls == 2
        fresh_sid = fresh["sessionId"]
        gates["fresh"].set()
        assert wait_until(lambda: service.status()["mode"] == "real", timeout=5.0)
        assert wait_until(lambda: staging_gone(tmp_path, fresh_sid), timeout=5.0)
        assert client.get(f"/api/auth/qr/{fresh_sid}").json()["status"] == "authenticated"
        assert client.get(f"/api/auth/qr/{late_sid}").json()["status"] == "expired"
        assert client.get("/api/status").json()["account"] == {"nickname": "用户fresh", "userId": "user-fresh"}
        assert json.loads(auth_path.read_text(encoding="utf-8"))["userId"] == "user-fresh"


def test_qr_refreshed_true_authenticates_without_session(tmp_path):
    app, service, state, gates = make_qr_env(tmp_path, queue=[{"refreshed": True}], with_auth=True, available=False)
    assert service.status()["mode"] == "welcome" and service.status()["authenticated"] is False
    with TestClient(app) as client:
        response = client.post("/api/auth/qr", json={})
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "authenticated" and body["sessionId"] is None and body["qrSvg"] is None
        assert body["expiresInSeconds"] == 0 and isinstance(body["message"], str) and body["message"]
        assert state.qr_calls == 1 and state.qr_complete_calls == []
        assert not any(item["staging"] for item in state.created), "refreshed 路径不应创建 staging api / 后台线程"
        status = client.get("/api/status").json()
        assert status["mode"] == "real" and status["authenticated"] is True
        assert status["account"] == {"nickname": "旧账号", "userId": "111"}
        # refreshed=True 意味着刷新后凭据可用；fake 在这里把 available 置真（真实库会重新检查）
        state.available = True
        assert client.get("/api/snapshot").status_code == 200
        assert client.get("/api/snapshot").json()["mode"] == "real"
        # 再次调用：fake 默认返回 refreshed=True，保持已认证且无新会话
        again = client.post("/api/auth/qr", json={}).json()
        assert again["status"] == "authenticated" and again["sessionId"] is None


def test_qr_refreshed_while_in_demo_switches_to_real(tmp_path):
    app, service, state, gates = make_qr_env(tmp_path, queue=[{"refreshed": True}], with_auth=True, available=False)
    with TestClient(app) as client:
        assert client.post("/api/demo/enter", json={}).json()["status"]["mode"] == "demo"
        response = client.post("/api/auth/qr", json={})
        assert response.status_code == 200 and response.json()["status"] == "authenticated"
        assert client.get("/api/status").json()["mode"] == "real"


def test_logout_cancels_waiting_qr_and_invalidates_it(tmp_path):
    app, service, state, gates = make_qr_env(tmp_path, queue=[qr_payload("a")], gate_ids=["a"])
    auth_path = tmp_path / "data" / "auth.json"
    with TestClient(app) as client:
        sid = client.post("/api/auth/qr", json={}).json()["sessionId"]
        response = client.post("/api/auth/logout", json={})
        assert response.status_code == 200 and response.json()["mode"] == "welcome"
        poll = client.get(f"/api/auth/qr/{sid}").json()
        assert poll["status"] == "failed" and "取消" in poll["message"]
        gates["a"].set()
        assert wait_until(lambda: "a" in state.qr_completed_calls, timeout=5.0)
        assert wait_until(lambda: staging_gone(tmp_path, sid), timeout=5.0)
        time.sleep(0.05)
        assert client.get("/api/status").json()["mode"] == "welcome"
        assert not auth_path.exists()
        assert client.get(f"/api/auth/qr/{sid}").json()["status"] == "failed"


def test_enter_demo_cancels_waiting_qr_and_late_success_is_ignored(tmp_path):
    app, service, state, gates = make_qr_env(tmp_path, queue=[qr_payload("a")], gate_ids=["a"])
    auth_path = tmp_path / "data" / "auth.json"
    with TestClient(app) as client:
        sid = client.post("/api/auth/qr", json={}).json()["sessionId"]
        entered = client.post("/api/demo/enter", json={})
        assert entered.status_code == 200 and entered.json()["status"]["mode"] == "demo"
        poll = client.get(f"/api/auth/qr/{sid}").json()
        assert poll["status"] == "failed" and poll["message"]
        gates["a"].set()
        assert wait_until(lambda: "a" in state.qr_completed_calls, timeout=5.0)
        assert wait_until(lambda: staging_gone(tmp_path, sid), timeout=5.0)
        time.sleep(0.05)
        # 旧会话在 demo 中完成：不得把模式切到 real，也不得留下 auth.json
        assert client.get("/api/status").json()["mode"] == "demo"
        assert not auth_path.exists()
        snapshot = client.get("/api/snapshot").json()
        assert snapshot["mode"] == "demo" and snapshot["summary"]["deviceCount"] == 20


def test_qr_get_login_data_failure_returns_QR_FAILED(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    state = FakeApiState()
    state.qr_get_error = requests.ConnectionError("https://example.invalid/loginUrl?token=" + SECRET)
    app, service = build_service(tmp_path, state=state, specs=FakeSpecClient(all_specs()))
    with TestClient(app) as client:
        response = client.post("/api/auth/qr", json={})
        assert response.status_code == 502 and response.json()["error"]["code"] == "QR_FAILED"
        assert response.json()["error"]["message"] and SECRET not in response.text
        assert SECRET not in caplog.text
        assert client.get("/api/status").json()["mode"] == "welcome"
        assert SECRET not in caplog.text


def test_qr_incomplete_auth_data_marks_failed_without_committing(tmp_path):
    app, service, state, gates = make_qr_env(tmp_path, queue=[qr_payload("inc")], gate_ids=["inc"])
    state.qr_auth["inc"] = {"userId": "only-user-id"}  # 缺少 ua/ssecurity/cUserId/serviceToken
    auth_path = tmp_path / "data" / "auth.json"
    with TestClient(app) as client:
        sid = client.post("/api/auth/qr", json={}).json()["sessionId"]
        gates["inc"].set()
        assert wait_until(lambda: "inc" in state.qr_completed_calls, timeout=5.0)
        poll = None
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            poll = client.get(f"/api/auth/qr/{sid}").json()
            if poll["status"] != "waiting":
                break
            time.sleep(0.01)
        assert poll is not None and poll["status"] == "failed"
        assert "不完整" in poll["message"]
        assert client.get("/api/status").json()["mode"] == "welcome"
        assert not auth_path.exists()
        assert wait_until(lambda: staging_gone(tmp_path, sid), timeout=5.0)


def test_two_different_qr_sessions_have_distinct_ids_and_cannot_coexist(tmp_path):
    app, service, state, gates = make_qr_env(
        tmp_path, queue=[qr_payload("one"), qr_payload("two")], gate_ids=["one", "two"],
    )
    with TestClient(app) as client:
        first = client.post("/api/auth/qr", json={}).json()
        second = client.post("/api/auth/qr", json={}).json()
        assert first["sessionId"] == second["sessionId"]
        assert state.qr_calls == 1 and state.qr_complete_calls == ["one"]
        assert state.qr_gates["two"].is_set() is False
    gates["one"].set()
    wait_until(lambda: "one" in state.qr_completed_calls)
    wait_until(lambda: staging_gone(tmp_path, first["sessionId"]))

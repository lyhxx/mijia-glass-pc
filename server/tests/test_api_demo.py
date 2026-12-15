"""HTTP 层测试：welcome/demo 状态机、演示控制与场景、统一错误响应、CORS。"""
from __future__ import annotations

import logging
import os
from datetime import datetime

import pytest


def error_of(response) -> dict:
    body = response.json()
    assert set(body) == {"error"}, body
    assert set(body["error"]) == {"code", "message"}, body
    assert isinstance(body["error"]["code"], str) and body["error"]["code"]
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]
    assert "Traceback" not in response.text
    assert response.headers["content-type"].startswith("application/json")
    return body["error"]


def test_health(bare_client):
    response = bare_client.get("/api/health")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    body = response.json()
    assert body == {"ok": True, "version": "1.0.0", "pid": os.getpid()}


def test_status_welcome(bare_client):
    response = bare_client.get("/api/status")
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "ok": True, "version": "1.0.0", "mode": "welcome", "authenticated": False,
        "account": None, "demoAvailable": True, "mijiaApiVersion": "5.0.0",
    }


def test_welcome_state_rejects_snapshot_control_scene(bare_client):
    response = bare_client.get("/api/snapshot")
    assert response.status_code == 409 and error_of(response)["code"] == "NO_ACTIVE_SESSION"

    response = bare_client.post("/api/devices/yunqi-living-ceiling/control", json={"capability": "power", "value": True})
    assert response.status_code == 409 and error_of(response)["code"] == "NO_ACTIVE_SESSION"

    response = bare_client.post("/api/scenes/scene-movie/run")
    assert response.status_code == 409 and error_of(response)["code"] == "NO_ACTIVE_SESSION"

    # 即使携带 refresh=true 也不能绕过 welcome 检查
    response = bare_client.get("/api/snapshot?refresh=true")
    assert response.status_code == 409 and error_of(response)["code"] == "NO_ACTIVE_SESSION"

    # welcome 下 leave 是幂等的；logout 也不报错
    assert bare_client.post("/api/session/leave").json()["mode"] == "welcome"
    assert bare_client.post("/api/auth/logout").json()["mode"] == "welcome"


def test_demo_enter_and_snapshot(demo_client):
    response = demo_client.get("/api/status")
    assert response.status_code == 200 and response.json()["mode"] == "demo"
    assert response.json()["authenticated"] is False
    assert response.json()["account"] == {"nickname": "林逸", "userId": "demo"}

    response = demo_client.post("/api/demo/enter", json={})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"status", "snapshot"}
    assert body["status"]["mode"] == "demo" and body["status"]["account"] == {"nickname": "林逸", "userId": "demo"}
    assert body["status"]["authenticated"] is False
    snapshot = body["snapshot"]
    assert snapshot["mode"] == "demo"
    assert snapshot["summary"] == {"deviceCount": 20, "onlineCount": 19, "roomCount": 10, "sceneCount": 7}
    assert len(snapshot["homes"]) == 2 and len(snapshot["devices"]) == 20 and len(snapshot["scenes"]) == 7
    # ISO 时间可解析
    parsed = datetime.fromisoformat(snapshot["generatedAt"].replace("Z", "+00:00"))
    assert parsed.tzinfo is not None
    # 可选字段缺失（不是 null）：demo 设备没有 shared，boolean 能力没有 range/options
    for device in snapshot["devices"]:
        assert "shared" not in device
        for capability in device["capabilities"]:
            if capability["type"] == "boolean":
                assert "range" not in capability and "options" not in capability
            elif capability["type"] == "range":
                assert set(capability["range"]) >= {"min", "max", "step"}
                assert "options" not in capability
            else:
                assert capability["options"] and "range" not in capability

    response = demo_client.get("/api/snapshot")
    assert response.status_code == 200
    again = response.json()
    assert again["mode"] == "demo" and again["summary"] == snapshot["summary"]
    assert again["devices"][0]["state"] == snapshot["devices"][0]["state"]


def test_demo_control_http(demo_client):
    demo_client.post("/api/demo/enter")
    response = demo_client.post(
        "/api/devices/yunqi-living-ceiling/control",
        json={"capability": "brightness", "value": 60},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"device", "message"}
    assert body["message"] == "已调至 60%"
    assert body["device"]["id"] == "yunqi-living-ceiling"
    assert body["device"]["state"]["brightness"] == 60
    assert body["device"]["state"]["power"] is True
    # 其它读数字段原样保留
    assert body["device"]["state"]["temperature"] == 24.6
    assert body["device"]["state"]["pm25"] == 12

    # 通过 snapshot 再确认内存状态已改变
    snapshot = demo_client.get("/api/snapshot").json()
    ceiling = next(device for device in snapshot["devices"] if device["id"] == "yunqi-living-ceiling")
    assert ceiling["state"]["brightness"] == 60

    # 枚举与布尔
    response = demo_client.post("/api/devices/yunqi-living-ac/control", json={"capability": "mode", "value": "heat"})
    assert response.status_code == 200 and response.json()["device"]["state"]["mode"] == "heat"
    response = demo_client.post("/api/devices/yunqi-living-ac/control", json={"capability": "power", "value": False})
    assert response.status_code == 200 and response.json()["device"]["state"]["power"] is False
    assert response.json()["message"] == "已关闭"


def test_demo_control_validate_errors_http(demo_client):
    demo_client.post("/api/demo/enter")

    response = demo_client.post("/api/devices/yunqi-living-ceiling/control", json={"capability": "brightness", "value": 101})
    assert response.status_code == 422 and error_of(response)["code"] == "INVALID_VALUE"

    response = demo_client.post("/api/devices/yunqi-living-ceiling/control", json={"capability": "brightness", "value": "60"})
    assert response.status_code == 422 and error_of(response)["code"] == "INVALID_VALUE"

    response = demo_client.post("/api/devices/yunqi-living-ac/control", json={"capability": "mode", "value": "cold"})
    assert response.status_code == 422 and error_of(response)["code"] == "INVALID_VALUE"

    response = demo_client.post("/api/devices/yunqi-living-ceiling/control", json={"capability": "power", "value": 1})
    assert response.status_code == 422 and error_of(response)["code"] == "INVALID_VALUE"

    response = demo_client.post("/api/devices/yunqi-living-ceiling/control", json={"capability": "volume", "value": 50})
    assert response.status_code == 400 and error_of(response)["code"] == "CAPABILITY_UNSUPPORTED"

    response = demo_client.post("/api/devices/yunqi-second-ceiling/control", json={"capability": "power", "value": True})
    assert response.status_code == 409 and error_of(response)["code"] == "DEVICE_OFFLINE"

    response = demo_client.post("/api/devices/nope/control", json={"capability": "power", "value": True})
    assert response.status_code == 404 and error_of(response)["code"] == "DEVICE_NOT_FOUND"

    # 请求体不合法：统一为 422 INVALID_VALUE
    for kwargs in (
        {"json": {}},
        {"json": {"capability": "brightness"}},
        {"json": {"capability": 123, "value": 60}},
        {"json": {"capability": "brightness", "value": None}},
        {"json": ["not", "an", "object"]},
        {"content": b"not json", "headers": {"Content-Type": "application/json"}},
    ):
        response = demo_client.post("/api/devices/yunqi-living-ceiling/control", **kwargs)
        assert response.status_code == 422, (kwargs, response.status_code, response.text)
        assert error_of(response)["code"] == "INVALID_VALUE"

    # 错误请求没有改变状态
    snapshot = demo_client.get("/api/snapshot").json()
    ceiling = next(device for device in snapshot["devices"] if device["id"] == "yunqi-living-ceiling")
    assert ceiling["state"]["brightness"] == 68 and ceiling["state"]["power"] is True


def test_demo_scene_http(demo_client):
    demo_client.post("/api/demo/enter")
    response = demo_client.post("/api/scenes/scene-movie/run", json={})
    assert response.status_code == 200
    assert response.json() == {"ok": True, "message": "场景已执行"}
    snapshot = demo_client.get("/api/snapshot").json()
    devices = {device["id"]: device for device in snapshot["devices"]}
    assert devices["yunqi-living-ceiling"]["state"]["brightness"] == 18
    assert devices["yunqi-sheer-curtain"]["state"]["position"] == 0
    assert devices["yunqi-xiaoai-speaker"]["state"]["volume"] == 55

    response = demo_client.post("/api/scenes/unknown-scene/run")
    assert response.status_code == 404 and error_of(response)["code"] == "SCENE_NOT_FOUND"


def test_demo_leave_and_reenter_resets_state(demo_client):
    demo_client.post("/api/demo/enter")
    demo_client.post("/api/devices/yunqi-living-ceiling/control", json={"capability": "brightness", "value": 11})
    response = demo_client.post("/api/session/leave", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "welcome" and body["authenticated"] is False and body["account"] is None
    assert demo_client.get("/api/snapshot").status_code == 409

    entered = demo_client.post("/api/demo/enter").json()
    ceiling = next(device for device in entered["snapshot"]["devices"] if device["id"] == "yunqi-living-ceiling")
    assert ceiling["state"]["brightness"] == 68

    # 已在 demo 时再次 enter：不重置（保持当前状态）
    demo_client.post("/api/devices/yunqi-living-ceiling/control", json={"capability": "brightness", "value": 22})
    again = demo_client.post("/api/demo/enter").json()
    ceiling = next(device for device in again["snapshot"]["devices"] if device["id"] == "yunqi-living-ceiling")
    assert ceiling["state"]["brightness"] == 22
    assert again["status"]["mode"] == "demo"


def test_unknown_route_and_method_are_unified_errors(demo_client):
    response = demo_client.get("/api/does-not-exist")
    assert response.status_code == 404 and error_of(response)["code"] == "NOT_FOUND"

    response = demo_client.get("/api/demo/enter")
    assert response.status_code == 405 and error_of(response)["code"] == "METHOD_NOT_ALLOWED"

    response = demo_client.delete("/api/status")
    assert response.status_code == 405 and error_of(response)["code"] == "METHOD_NOT_ALLOWED"


def test_cors_headers(demo_client):
    response = demo_client.get("/api/status", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "*"

    response = demo_client.options(
        "/api/demo/enter",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "*"
    allowed = response.headers.get("access-control-allow-methods", "")
    assert "POST" in allowed and "GET" in allowed and "OPTIONS" in allowed

    # 错误响应同样带 CORS 头，前端可读 error.message
    response = demo_client.post("/api/scenes/no-such-scene/run", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 404
    assert response.headers.get("access-control-allow-origin") == "*"
    assert response.json()["error"]["code"] == "SCENE_NOT_FOUND"


def test_unexpected_exception_returns_unified_500_without_leaking_details(tmp_path, caplog):
    """未处理异常也不能返回堆栈/异常文本，必须走统一错误结构。"""
    import logging as _logging

    from fastapi.testclient import TestClient

    from tests.helpers import build_service

    caplog.set_level(_logging.DEBUG)
    app, service = build_service(tmp_path, demo=True)

    @app.get("/api/__boom")
    def _boom():
        raise RuntimeError("boom SECRET-EXCEPTION-TEXT https://example.invalid/?token=abc")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/__boom")
        assert response.status_code == 500
        assert response.headers["content-type"].startswith("application/json")
        assert response.json() == {"error": {"code": "INTERNAL_ERROR", "message": "服务内部出现错误，请稍后重试"}}
        assert "SECRET-EXCEPTION-TEXT" not in response.text and "Traceback" not in response.text
        assert "SECRET-EXCEPTION-TEXT" not in caplog.text
        # 服务仍可用
        assert client.get("/api/health").status_code == 200


def test_head_or_other_unknown_endpoints_are_json(bare_client):
    response = bare_client.get("/api/status/extra/unknown")
    assert response.status_code == 404 and error_of(response)["code"] == "NOT_FOUND"


def test_welcome_rejects_device_insights(bare_client):
    response = bare_client.get("/api/devices/yunqi-study-plug/insights")
    assert response.status_code == 409 and error_of(response)["code"] == "NO_ACTIVE_SESSION"


def test_demo_device_insights_energy_and_climate(demo_client):
    # 计量插座：现在功率 + 今日/本周/累计用电 + 7 天用电序列
    response = demo_client.get("/api/devices/yunqi-study-plug/insights")
    assert response.status_code == 200
    plug = response.json()
    assert plug["deviceId"] == "yunqi-study-plug" and plug["source"] == "demo"
    assert plug["temperature"] is None and plug["humidity"] is None
    energy = plug["energy"]
    assert energy["available"] is True and energy["currentPowerW"] == 86.5
    assert energy["weekKwh"] == 3.1 and energy["totalKwh"] == 128.6
    assert energy["todayKwh"] == energy["daily"][-1]["kwh"] == 0.49
    assert len(energy["daily"]) == 7 and all(item["label"] and item["date"] for item in energy["daily"])
    assert round(sum(item["kwh"] for item in energy["daily"]), 2) == energy["weekKwh"]

    # 墙壁开关：同样有计量历史
    switch = demo_client.get("/api/devices/yunqi-entry-switch/insights").json()
    assert switch["energy"]["available"] is True and switch["energy"]["currentPowerW"] == 24.8
    assert len(switch["energy"]["daily"]) == 7
    # 关闭后功率归零，但当日/本周/累计用电记录仍保留
    assert demo_client.post("/api/devices/yunqi-entry-switch/control", json={"capability": "power", "value": False}).status_code == 200
    off = demo_client.get("/api/devices/yunqi-entry-switch/insights").json()["energy"]
    assert off["currentPowerW"] == 0.0 and off["weekKwh"] == 1.68 and len(off["daily"]) == 7

    # 温湿度计：24 小时历史，最后一点等于当前读数
    sensor = demo_client.get("/api/devices/yunqi-kitchen-sensor/insights").json()
    assert sensor["energy"]["available"] is False and sensor["energy"]["daily"] == []
    assert sensor["energy"]["message"]
    for key, current, decimals in (("temperature", 26.1, 1), ("humidity", 58, 0)):
        series = sensor[key]
        assert series["available"] is True and len(series["points"]) == 24
        assert series["current"] == current and series["points"][-1]["value"] == current
        assert series["minimum"] <= series["average"] <= series["maximum"]
        assert all(len(point["label"]) == 5 and point["label"][2] == ":" for point in series["points"])
    assert sensor["temperature"]["unit"] == "°C" and sensor["humidity"]["unit"] == "%"

    # 普通灯具：没有用电/温湿度历史时给出说明，而不是伪造数据
    light = demo_client.get("/api/devices/yunqi-living-ceiling/insights").json()
    assert light["energy"]["available"] is False and light["energy"]["daily"] == []
    assert light["temperature"] is None and light["humidity"] is None
    assert light["energy"]["message"]

    missing = demo_client.get("/api/devices/no-such-device/insights")
    assert missing.status_code == 404 and error_of(missing)["code"] == "DEVICE_NOT_FOUND"

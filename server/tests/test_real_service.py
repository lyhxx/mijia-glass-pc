"""真实模式服务测试：构造的 homes/devices/spec + fake api（不联网、不用真实账号）。"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime

import pytest
import requests
from fastapi.testclient import TestClient
from mijiaAPI import APIError, LoginError

from app.mijia_adapter import build_real_energy
from app.main import create_app
from tests.helpers import (
    SPEC_AC,
    SPEC_LIGHT,
    SPEC_PLAIN,
    SPEC_READONLY_LIGHT,
    SPEC_SENSOR,
    FakeApiState,
    FakeClock,
    FakeSpecClient,
    all_specs,
    auth_payload,
    build_service,
    make_spec,
    prop,
    sample_homes,
    service,
    write_auth,
)


def real_env(tmp_path, *, authenticated=True, available=True, clock=None, state=None, specs=None, settings_kwargs=None):
    data_dir = tmp_path / "data"
    if authenticated:
        write_auth(data_dir / "auth.json")
    state = state or FakeApiState()
    state.available = available
    specs = specs if specs is not None else FakeSpecClient(all_specs())
    app, service = build_service(
        tmp_path, state=state, specs=specs, clock=clock or FakeClock(1000.0), settings_kwargs=settings_kwargs,
    )
    return app, service, state, specs


def error_code(response) -> str:
    assert response.headers["content-type"].startswith("application/json")
    return response.json()["error"]["code"]


def by_id(snapshot: dict) -> dict[str, dict]:
    return {device["id"]: device for device in snapshot["devices"]}


# ---------------------------------------------------------------------------
# 启动状态机
# ---------------------------------------------------------------------------


def test_startup_with_valid_auth_enters_real(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    assert state.available_calls >= 1
    status = service.status()
    assert status["mode"] == "real" and status["authenticated"] is True
    assert status["account"] == {"nickname": "测试账号", "userId": "10001"}
    assert status["version"] == "1.0.0" and status["demoAvailable"] is True and status["ok"] is True
    with TestClient(app) as client:
        body = client.get("/api/status").json()
        assert body == status
        response = client.get("/api/snapshot")
        assert response.status_code == 200 and response.json()["mode"] == "real"


def test_startup_with_invalid_auth_stays_welcome(tmp_path):
    app, service, state, specs = real_env(tmp_path, available=False)
    status = service.status()
    assert status["mode"] == "welcome" and status["authenticated"] is False and status["account"] is None
    assert state.available_calls >= 1
    with TestClient(app) as client:
        assert client.get("/api/snapshot").status_code == 409
        assert error_code(client.get("/api/snapshot")) == "NO_ACTIVE_SESSION"


def test_startup_with_corrupt_auth_json_degrades_to_welcome(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "auth.json").write_text("{not valid json", encoding="utf-8")
    state = FakeApiState()
    app, service = build_service(tmp_path, state=state, specs=FakeSpecClient(all_specs()))
    status = service.status()
    assert status["mode"] == "welcome" and status["authenticated"] is False and status["account"] is None
    assert state.available_calls == 0
    with TestClient(app) as client:
        assert client.get("/api/snapshot").status_code == 409
    assert (data_dir / "auth.json").exists(), "损坏的 auth.json 不应被自动删除（留给用户重新登录）"


def test_demo_flag_ignores_auth_and_never_touches_api(tmp_path):
    data_dir = tmp_path / "data"
    write_auth(data_dir / "auth.json")
    state = FakeApiState()
    specs = FakeSpecClient(all_specs())
    app, service = build_service(tmp_path, demo=True, state=state, specs=specs)
    assert service.status()["mode"] == "demo"
    assert service.status()["account"] == {"nickname": "林逸", "userId": "demo"}
    assert state.available_calls == 0 and state.created == [] and specs.calls == []
    assert state.homes_calls == 0 and len(state.prop_calls) == 0
    snapshot = service.get_snapshot()
    assert snapshot["mode"] == "demo" and snapshot["summary"]["deviceCount"] == 20


# ---------------------------------------------------------------------------
# 真实快照映射
# ---------------------------------------------------------------------------


def test_real_snapshot_mapping_homes_devices_rooms_shared_scenes(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    with TestClient(app) as client:
        response = client.get("/api/snapshot")
        assert response.status_code == 200
        raw = response.text
        snapshot = response.json()

    assert snapshot["mode"] == "real"
    parsed = datetime.fromisoformat(snapshot["generatedAt"].replace("Z", "+00:00"))
    assert parsed.tzinfo is not None
    assert snapshot["energy"] == build_real_energy()
    assert snapshot["energy"]["available"] is False and snapshot["energy"]["previousKwh"] is None
    assert snapshot["energy"]["totalKwh"] == 0 and snapshot["energy"]["daily"] == [] and snapshot["energy"]["breakdown"] == []
    assert snapshot["notices"] == []
    assert snapshot["summary"] == {"deviceCount": 8, "onlineCount": 7, "roomCount": 4, "sceneCount": 3}
    assert len(snapshot["devices"]) == 8
    devices = by_id(snapshot)

    # homes 来自接口：4 个房间（含空房间与仅 1 台的 h2）；共享设备不产生家庭
    homes = {home["id"]: home for home in snapshot["homes"]}
    assert [home["name"] for home in snapshot["homes"]] == ["测试之家", "第二套房"]
    h1, h2 = homes["h1"], homes["h2"]
    assert h1["roomCount"] == 3 and h1["deviceCount"] == 6 and h1["onlineCount"] == 5
    assert [(room["name"], room["deviceCount"]) for room in h1["rooms"]] == [("客厅", 4), ("卧室", 1), ("空房间", 0)]
    assert h2["roomCount"] == 1 and h2["deviceCount"] == 1 and h2["onlineCount"] == 1
    assert h2["rooms"] == [{"id": "r4", "name": "书房", "deviceCount": 1}]

    # 真实设备的名称 / 型号 / 家庭 / 房间来自接口与 roomlist[].dids
    light = devices["did-light-1"]
    assert light["name"] == "客厅主灯" and light["model"] == "yeelink.light.test"
    assert light["category"] == "light"
    assert (light["homeId"], light["homeName"], light["roomId"], light["roomName"]) == ("h1", "测试之家", "r1", "客厅")
    assert light["online"] is True and "shared" not in light
    assert light["state"] == {"power": True, "brightness": 42, "colorTemp": 3800}
    assert [cap["key"] for cap in light["capabilities"]] == ["power", "brightness", "colorTemp"]
    assert light["capabilities"][1]["range"] == {"min": 0, "max": 100, "step": 1, "unit": "%"}
    assert light["capabilities"][2]["range"] == {"min": 2700, "max": 6500, "step": 100, "unit": "K"}

    # 传感器：仅读数，capabilities=[]
    sensor = devices["did-sensor-1"]
    assert sensor["category"] == "sensor" and sensor["capabilities"] == []
    assert sensor["state"] == {"temperature": 23.4, "humidity": 55, "pm25": 18, "battery": 86}
    assert sensor["roomName"] == "客厅"

    # 空调：enum option token 字符串 + 读数温度 + 中文 label
    ac = devices["did-ac-1"]
    assert ac["category"] == "air-conditioner" and ac["roomName"] == "卧室"
    assert [cap["key"] for cap in ac["capabilities"]] == ["power", "mode", "targetTemp", "fanSpeed"]
    assert ac["state"] == {
        "power": True, "mode": "2", "targetTemp": 24.5, "fanSpeed": "1", "temperature": 25.2,
    }
    mode_cap = next(cap for cap in ac["capabilities"] if cap["key"] == "mode")
    assert mode_cap["type"] == "enum"
    assert mode_cap["options"] == [{"value": "2", "label": "制冷"}, {"value": "5", "label": "制热"}]
    assert all(isinstance(value, str) and value in {"2", "5"} for value in [ac["state"]["mode"]])
    fan_cap = next(cap for cap in ac["capabilities"] if cap["key"] == "fanSpeed")
    assert fan_cap["options"] == [{"value": "0", "label": "自动"}, {"value": "1", "label": "一档"}]
    target_cap = next(cap for cap in ac["capabilities"] if cap["key"] == "targetTemp")
    assert target_cap["range"] == {"min": 16, "max": 31, "step": 0.5, "unit": "℃"}

    # 只读能力保留 writable=false，并回填读数
    ro = devices["did-ro-light-1"]
    assert [cap["writable"] for cap in ro["capabilities"]] == [False, False]
    assert ro["state"] == {"power": True, "brightness": 30}

    # 未归属房间的设备 -> 未分配；spec 未映射类型时分类回退到 model 关键词
    orphan = devices["did-orphan-1"]
    assert orphan["roomId"] == "h1:unassigned" and orphan["roomName"] == "未分配"
    assert orphan["homeId"] == "h1" and orphan["homeName"] == "测试之家"
    plain = devices["did-plain-1"]
    assert plain["category"] == "other" and plain["capabilities"] == [] and plain["state"] == {}
    assert plain["roomName"] == "书房" and plain["homeId"] == "h2"

    # 离线设备：仍列出并带能力，但不查属性、state 为空
    offline = devices["did-offline-1"]
    assert offline["online"] is False and "shared" not in offline
    assert [cap["key"] for cap in offline["capabilities"]] == ["power", "brightness", "colorTemp"]
    assert offline["state"] == {}

    # 共享设备：homeId=shared / homeName=共享设备 / 未分配 / shared=true
    shared = devices["did-shared-1"]
    assert shared["shared"] is True and shared["homeId"] == "shared" and shared["homeName"] == "共享设备"
    assert shared["roomName"] == "未分配" and shared["roomId"] == "shared:unassigned"
    assert shared["category"] == "light" and shared["state"] == {"power": True, "brightness": 70, "colorTemp": 4000}

    # 场景：homeName 对齐、kind 由名称关键词映射
    assert [(scene["id"], scene["name"], scene["kind"], scene["homeId"], scene["homeName"]) for scene in snapshot["scenes"]] == [
        ("s-morning", "晨起模式", "morning", "h1", "测试之家"),
        ("s-movie", "观影模式", "movie", "h1", "测试之家"),
        ("s-custom", "周末小憩", "automation", "h2", "第二套房"),
    ]

    # 原始 JSON：可选字段省略而不是 null；可空字段保留 null
    assert '"previousKwh":null' in raw
    assert '"shared":true' in raw
    assert raw.count('"shared":true') == 1, "只有共享设备带 shared 字段"
    assert raw.count('"homeId":"shared"') == 1
    own_light_raw = json.dumps(light, ensure_ascii=False)
    assert '"shared"' not in own_light_raw
    power_cap = light["capabilities"][0]
    assert power_cap == {"key": "power", "type": "boolean", "label": "开关", "writable": True}
    assert set(power_cap) == {"key", "type", "label", "writable"}
    assert "options" not in light["capabilities"][1] and "range" in light["capabilities"][1]
    assert "range" not in mode_cap and "options" in mode_cap

    # 规格按 spec_type 去重批量获取（不重复请求）
    assert len(specs.calls) == 1
    assert len(specs.calls[0]) == len(set(specs.calls[0])) == 5
    assert set(specs.calls[0]) == {SPEC_LIGHT, SPEC_AC, SPEC_SENSOR, SPEC_READONLY_LIGHT, SPEC_PLAIN}

    # 属性批量读取：一次调用（18 条 ≤ 50），只查在线设备的可读属性
    assert len(state.prop_calls) == 1
    queries = state.prop_calls[0]
    assert len(queries) == 18
    assert all(set(query) == {"did", "siid", "piid"} for query in queries)
    queried_dids = {query["did"] for query in queries}
    assert queried_dids == {"did-light-1", "did-ac-1", "did-sensor-1", "did-ro-light-1", "did-shared-1"}
    assert "did-offline-1" not in queried_dids and "did-orphan-1" not in queried_dids and "did-plain-1" not in queried_dids
    assert ("did-light-1", 2, 1) in {(q["did"], q["siid"], q["piid"]) for q in queries}
    # 指示灯的 (3,1) 从未被查询/控制；设备信息服务的 manufacturer 也不在查询里
    assert ("did-light-1", 3, 1) not in {(q["did"], q["siid"], q["piid"]) for q in queries}


def test_shared_dedupe_unknown_home_and_unassigned(tmp_path):
    state = FakeApiState()
    # 共享列表中重复出现自有设备：应被去重（自有版本优先）
    state.shared.append({"did": "did-light-1", "name": "重复的灯", "model": "x", "spec_type": SPEC_LIGHT, "home_id": "shared", "isOnline": True})
    # 一个 home_id 不在 homes 列表里的设备
    state.devices.append({"did": "did-missing-home", "name": "外来设备", "model": "unknown.thing", "spec_type": SPEC_PLAIN, "home_id": "h-missing", "isOnline": True})
    app, service, state, specs = real_env(tmp_path, state=state)
    snapshot = service.get_snapshot()
    devices = by_id(snapshot)
    assert snapshot["summary"]["deviceCount"] == 9
    assert len(snapshot["devices"]) == 9
    assert "shared" not in devices["did-light-1"], "重复的 shared 记录不能覆盖自有设备"
    assert devices["did-light-1"]["homeId"] == "h1" and devices["did-light-1"]["name"] == "客厅主灯"
    foreign = devices["did-missing-home"]
    assert foreign["homeId"] == "h-missing" and foreign["homeName"] == "未知家庭"
    assert foreign["roomId"] == "h-missing:unassigned" and foreign["roomName"] == "未分配"
    # 未知家庭的设备不进入任何 Home 的计数
    homes = {home["id"]: home for home in snapshot["homes"]}
    assert homes["h1"]["deviceCount"] == 6 and homes["h2"]["deviceCount"] == 1
    assert snapshot["summary"]["onlineCount"] == 8


def test_spec_fetch_failure_degrades_but_keeps_devices(tmp_path):
    specs = FakeSpecClient(all_specs(), failing={SPEC_AC})
    app, service, state, _ = real_env(tmp_path, specs=specs)
    snapshot = service.get_snapshot()
    devices = by_id(snapshot)
    ac = devices["did-ac-1"]
    assert ac["capabilities"] == [] and ac["state"] == {}
    assert ac["name"] == "卧室空调" and ac["roomName"] == "卧室" and ac["online"] is True
    assert ac["category"] == "air-conditioner"
    # 其它设备不受影响
    assert devices["did-light-1"]["state"]["brightness"] == 42
    assert devices["did-light-1"]["capabilities"]
    assert snapshot["notices"] == ["有 1 台设备的规格暂时无法获取，相关控制项暂不可用"]
    assert snapshot["summary"]["deviceCount"] == 8
    # 失败的规格没有对应的属性查询
    queried_dids = {query["did"] for query in state.prop_calls[0]}
    assert "did-ac-1" not in queried_dids


def test_missing_and_unknown_spec_types_are_notices(tmp_path):
    state = FakeApiState()
    state.devices.append({"did": "did-no-spec", "name": "无规格设备", "model": "unknown.thing", "home_id": "h1", "isOnline": True})
    state.devices.append({
        "did": "did-bad-spec", "name": "未知规格设备", "model": "unknown.other", "home_id": "h1", "isOnline": True,
        "spec_type": "urn:miot-spec-v2:device:weird:0000A0FF:unknown:1",
    })
    app, service, state, specs = real_env(tmp_path, state=state)
    snapshot = service.get_snapshot()
    devices = by_id(snapshot)
    for did in ("did-no-spec", "did-bad-spec"):
        assert devices[did]["capabilities"] == [] and devices[did]["state"] == {}
        assert devices[did]["online"] is True
    assert snapshot["notices"] == [
        "有 1 台设备缺少规格信息，暂时无法控制",
        "有 1 台设备的规格暂时无法获取，相关控制项暂不可用",
    ]
    assert snapshot["summary"]["deviceCount"] == 10


def test_scenes_and_shared_failures_degrade_with_notices(tmp_path):
    state = FakeApiState()
    state.scenes_error = RuntimeError("scenes fetch failed")
    state.shared_error = RuntimeError("shared fetch failed")
    app, service, state, specs = real_env(tmp_path, state=state)
    app2 = create_app(service.settings, service=service)
    with TestClient(app2) as client:
        response = client.get("/api/snapshot")
    assert response.status_code == 200
    snapshot = response.json()
    assert snapshot["scenes"] == [] and snapshot["summary"]["sceneCount"] == 0
    assert "did-shared-1" not in by_id(snapshot)
    assert snapshot["summary"]["deviceCount"] == 7
    assert snapshot["notices"] == [
        "共享设备列表暂时无法获取，请稍后刷新重试",
        "场景列表暂时无法获取，请稍后刷新重试",
    ]
    assert snapshot["homes"][0]["deviceCount"] == 6
    assert snapshot["devices"][0]["state"]["brightness"] == 42
    assert snapshot["summary"]["sceneCount"] == 0


def test_scene_auth_error_is_not_degraded(tmp_path):
    state = FakeApiState()
    state.scenes_error = LoginError(-1, "刷新Token失败，请重新登录")
    app, service, state, specs = real_env(tmp_path, state=state)
    with TestClient(app) as client:
        response = client.get("/api/snapshot")
        assert response.status_code == 401 and error_code(response) == "AUTH_REQUIRED"
        status = client.get("/api/status").json()
        assert status["mode"] == "welcome" and status["authenticated"] is False and status["account"] is None


# ---------------------------------------------------------------------------
# 批处理 / 缓存 / 认证
# ---------------------------------------------------------------------------


def test_prop_batches_respect_batch_size_and_single_failure_is_skipped(tmp_path):
    state = FakeApiState()
    state.prop_codes[("did-light-1", 2, 3)] = -704030013  # 单条 Property 不可读
    state.prop_codes[("did-sensor-1", 2, 9)] = -704042011  # 单条设备离线类错误
    app, service, state, specs = real_env(tmp_path, state=state, settings_kwargs={"prop_batch_size": 3})
    snapshot = service.get_snapshot()
    devices = by_id(snapshot)
    batches = state.prop_calls
    assert len(batches) == 6, "18 条查询、每批 3 条 -> 6 批"
    assert all(1 <= len(batch) <= 3 for batch in batches)
    assert sum(len(batch) for batch in batches) == 18
    # 单条失败只缺该字段，不阻塞其它字段，也不产生 notice
    assert devices["did-light-1"]["state"] == {"power": True, "brightness": 42}
    assert devices["did-light-1"]["capabilities"][2]["key"] == "colorTemp"
    assert devices["did-sensor-1"]["state"] == {"temperature": 23.4, "humidity": 55, "battery": 86}
    assert devices["did-ac-1"]["state"]["temperature"] == 25.2
    assert snapshot["notices"] == []
    assert snapshot["summary"]["onlineCount"] == 7


def test_prop_batch_exception_degrades_and_keeps_serving(tmp_path):
    state = FakeApiState()
    state.props_errors = [requests.ConnectionError("simulated network down")]
    app, service, state, specs = real_env(tmp_path, state=state)
    snapshot = service.get_snapshot()
    assert snapshot["summary"]["deviceCount"] == 8
    assert snapshot["notices"] == ["有 1 批设备状态读取失败，已显示可用数据"]
    # 数据没读到：在线设备的 state 为空，但能力/设备仍然列出
    assert by_id(snapshot)["did-light-1"]["capabilities"]
    assert by_id(snapshot)["did-light-1"]["state"] == {}
    assert service.status()["mode"] == "real", "非认证异常不应把模式切走"
    # 下一次（缓存过期后）可以恢复
    state.props_errors = None
    service._clock.advance(16)
    recovered = service.get_snapshot()
    assert by_id(recovered)["did-light-1"]["state"]["brightness"] == 42
    assert recovered["notices"] == []


def test_snapshot_cache_ttl_15s_refresh_and_auth_check(tmp_path):
    clock = FakeClock(1000.0)
    app, service, state, specs = real_env(tmp_path, clock=clock)
    with TestClient(app) as client:
        first = client.get("/api/snapshot")
        assert first.status_code == 200 and state.homes_calls == 1
        available_after_first = state.available_calls
        second = client.get("/api/snapshot")
        assert second.status_code == 200 and state.homes_calls == 1, "15 秒内应命中缓存"
        assert state.available_calls > available_after_first, "缓存命中也要检查认证"
        assert second.json()["generatedAt"] == first.json()["generatedAt"]

        clock.advance(14.9)
        assert client.get("/api/snapshot").status_code == 200 and state.homes_calls == 1
        # refresh=true 强制刷新
        refreshed = client.get("/api/snapshot?refresh=true")
        assert refreshed.status_code == 200 and state.homes_calls == 2
        clock.advance(15.0)
        expired = client.get("/api/snapshot")
        assert expired.status_code == 200 and state.homes_calls == 3, "超过 15 秒后缓存失效"

        # 缓存仍在 TTL 内，但认证已失效：不得用缓存短路，必须 401
        state.available = False
        denied = client.get("/api/snapshot")
        assert denied.status_code == 401 and error_code(denied) == "AUTH_REQUIRED"
        status = client.get("/api/status").json()
        assert status["mode"] == "welcome" and status["authenticated"] is False and status["account"] is None
        again = client.get("/api/snapshot")
        assert again.status_code == 409 and error_code(again) == "NO_ACTIVE_SESSION"
        # auth.json 没有被自动删除，之后可走 QR 的 refreshed=True 恢复
        assert (tmp_path / "data" / "auth.json").exists()


@pytest.mark.parametrize(
    "error, status, code, expect_real",
    [
        (LoginError(-1, "刷新Token失败，请重新登录"), 401, "AUTH_REQUIRED", False),
        (APIError(-10030, "无效的token（HTTP）"), 401, "AUTH_REQUIRED", False),
        (APIError(-704042011, "设备离线"), 502, "MIJIA_ERROR", True),
        (requests.ConnectionError("network down"), 502, "MIJIA_ERROR", True),
        (ValueError("unexpected homes payload"), 502, "MIJIA_ERROR", True),
    ],
)
def test_refresh_failures_are_mapped(tmp_path, error, status, code, expect_real):
    state = FakeApiState()
    state.homes_error = error
    app, service, state, specs = real_env(tmp_path, state=state)
    with TestClient(app) as client:
        response = client.get("/api/snapshot")
        assert response.status_code == status and error_code(response) == code
        assert response.json()["error"]["message"]
        assert "Traceback" not in response.text
        body = client.get("/api/status").json()
        if expect_real:
            assert body["mode"] == "real" and body["authenticated"] is True
        else:
            assert body["mode"] == "welcome" and body["authenticated"] is False and body["account"] is None
            # 再次读取：没有会话了
            assert client.get("/api/snapshot").status_code == 409


def test_devices_or_homes_not_list_is_degraged_to_502(tmp_path):
    state = FakeApiState()
    state.devices = {"not": "a list"}
    app, service, state, specs = real_env(tmp_path, state=state)
    with TestClient(app) as client:
        response = client.get("/api/snapshot")
        assert response.status_code == 502 and error_code(response) == "MIJIA_ERROR"
        assert client.get("/api/status").json()["mode"] == "real"


# ---------------------------------------------------------------------------
# 控制
# ---------------------------------------------------------------------------


def test_real_control_success_updates_cache_and_maps_raw_values(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    with TestClient(app) as client:
        snapshot = client.get("/api/snapshot").json()
        assert state.homes_calls == 1

        response = client.post("/api/devices/did-light-1/control", json={"capability": "brightness", "value": 55})
        assert response.status_code == 200
        body = response.json()
        assert body["message"] == "已调至 55%"
        assert body["device"]["state"]["brightness"] == 55
        assert body["device"]["state"]["power"] is True and body["device"]["state"]["colorTemp"] == 3800
        assert state.set_calls[-1] == {"did": "did-light-1", "siid": 2, "piid": 2, "value": 55}

        # 缓存中的状态同步更新，且不要求立即重读（仍是 1 次 homes 拉取）
        after = client.get("/api/snapshot").json()
        assert by_id(after)["did-light-1"]["state"]["brightness"] == 55
        assert state.homes_calls == 1

        # 布尔 -> raw bool；enum token -> 原始数字；range -> 数值
        response = client.post("/api/devices/did-light-1/control", json={"capability": "power", "value": False})
        assert response.status_code == 200 and response.json()["message"] == "已关闭"
        assert state.set_calls[-1] == {"did": "did-light-1", "siid": 2, "piid": 1, "value": False}
        assert response.json()["device"]["state"]["power"] is False

        response = client.post("/api/devices/did-ac-1/control", json={"capability": "mode", "value": "5"})
        assert response.status_code == 200 and response.json()["device"]["state"]["mode"] == "5"
        assert "制热" in response.json()["message"]
        assert state.set_calls[-1] == {"did": "did-ac-1", "siid": 2, "piid": 2, "value": 5}

        response = client.post("/api/devices/did-ac-1/control", json={"capability": "targetTemp", "value": 24.5})
        assert response.status_code == 200 and response.json()["device"]["state"]["targetTemp"] == 24.5
        assert state.set_calls[-1]["siid"] == 2 and state.set_calls[-1]["piid"] == 4 and state.set_calls[-1]["value"] == 24.5

        response = client.post("/api/devices/did-ac-1/control", json={"capability": "fanSpeed", "value": "1"})
        assert response.status_code == 200 and response.json()["device"]["state"]["fanSpeed"] == "1"
        assert state.set_calls[-1] == {"did": "did-ac-1", "siid": 3, "piid": 2, "value": 1}

        # 共享设备也能控制（did 来自共享列表）
        response = client.post("/api/devices/did-shared-1/control", json={"capability": "brightness", "value": 10})
        assert response.status_code == 200 and response.json()["device"]["state"]["brightness"] == 10
        assert state.set_calls[-1] == {"did": "did-shared-1", "siid": 2, "piid": 2, "value": 10}

        # 网关已接收（code=1）也算成功
        state.set_code = 1
        response = client.post("/api/devices/did-light-1/control", json={"capability": "brightness", "value": 60})
        assert response.status_code == 200
        assert response.json()["device"]["state"]["brightness"] == 60
        assert response.json()["message"] == "已调至 60%"
        state.set_code = 0


def test_real_control_failures(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    with TestClient(app) as client:
        client.get("/api/snapshot")

        # 业务失败码 -> 502 MIJIA_ERROR，缓存状态不变
        state.set_override = {"code": -704042011, "message": "设备离线"}
        response = client.post("/api/devices/did-light-1/control", json={"capability": "brightness", "value": 30})
        assert response.status_code == 502 and error_code(response) == "MIJIA_ERROR"
        assert "设备离线" in response.json()["error"]["message"]
        after = client.get("/api/snapshot").json()
        assert by_id(after)["did-light-1"]["state"]["brightness"] == 42

        state.set_override = None
        state.set_error = APIError(-704042011, "设备离线")
        response = client.post("/api/devices/did-light-1/control", json={"capability": "brightness", "value": 30})
        assert response.status_code == 502 and error_code(response) == "MIJIA_ERROR"
        assert client.get("/api/status").json()["mode"] == "real"

        state.set_error = requests.ConnectionError("simulated network down")
        response = client.post("/api/devices/did-light-1/control", json={"capability": "brightness", "value": 30})
        assert response.status_code == 502 and error_code(response) == "MIJIA_ERROR"
        assert client.get("/api/status").json()["mode"] == "real"

        state.set_error = LoginError(-1, "刷新Token失败，请重新登录")
        response = client.post("/api/devices/did-light-1/control", json={"capability": "brightness", "value": 30})
        assert response.status_code == 401 and error_code(response) == "AUTH_REQUIRED"
        status = client.get("/api/status").json()
        assert status["mode"] == "welcome" and status["authenticated"] is False
        assert client.post("/api/devices/did-light-1/control", json={"capability": "brightness", "value": 30}).status_code == 409


def test_real_control_validation_and_errors_do_not_call_set(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    with TestClient(app) as client:
        client.get("/api/snapshot")
        cases = [
            ("did-light-1", {"capability": "volume", "value": 50}, 400, "CAPABILITY_UNSUPPORTED"),
            ("did-light-1", {"capability": "nonexistent", "value": 1}, 400, "CAPABILITY_UNSUPPORTED"),
            ("did-ro-light-1", {"capability": "power", "value": True}, 400, "CAPABILITY_UNSUPPORTED"),
            ("did-ro-light-1", {"capability": "brightness", "value": 30}, 400, "CAPABILITY_UNSUPPORTED"),
            ("did-plain-1", {"capability": "power", "value": True}, 400, "CAPABILITY_UNSUPPORTED"),
            ("did-light-1", {"capability": "brightness", "value": 101}, 422, "INVALID_VALUE"),
            ("did-light-1", {"capability": "brightness", "value": "55"}, 422, "INVALID_VALUE"),
            ("did-light-1", {"capability": "brightness", "value": True}, 422, "INVALID_VALUE"),
            ("did-light-1", {"capability": "power", "value": 1}, 422, "INVALID_VALUE"),
            ("did-ac-1", {"capability": "mode", "value": "9"}, 422, "INVALID_VALUE"),
            ("did-ac-1", {"capability": "mode", "value": 2}, 422, "INVALID_VALUE"),
            ("did-ac-1", {"capability": "targetTemp", "value": 24.3}, 422, "INVALID_VALUE"),
            ("did-ac-1", {"capability": "targetTemp", "value": 40}, 422, "INVALID_VALUE"),
            ("did-offline-1", {"capability": "power", "value": True}, 409, "DEVICE_OFFLINE"),
            ("did-offline-1", {"capability": "brightness", "value": 60}, 409, "DEVICE_OFFLINE"),
            ("did-offline-1", {"capability": "brightness", "value": 101}, 422, "INVALID_VALUE"),
            ("did-nope", {"capability": "power", "value": True}, 404, "DEVICE_NOT_FOUND"),
        ]
        for device_id, payload, status, code in cases:
            response = client.post(f"/api/devices/{device_id}/control", json=payload)
            assert response.status_code == status, (device_id, payload, response.status_code, response.text)
            assert error_code(response) == code
        assert state.set_calls == [], "任何被拒绝的请求都不应调用 set_devices_prop"


def test_real_control_without_prior_snapshot_builds_cache(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    with TestClient(app) as client:
        response = client.post("/api/devices/did-light-1/control", json={"capability": "power", "value": False})
        assert response.status_code == 200
        assert state.homes_calls == 1 and len(state.set_calls) == 1
        assert state.set_calls[0] == {"did": "did-light-1", "siid": 2, "piid": 1, "value": False}
        assert response.json()["device"]["state"]["power"] is False
        snapshot = client.get("/api/snapshot").json()
        assert by_id(snapshot)["did-light-1"]["state"]["power"] is False
        assert state.homes_calls == 1


# ---------------------------------------------------------------------------
# 场景
# ---------------------------------------------------------------------------


def test_real_scene_success_calls_run_scene_with_home_and_clears_cache(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    with TestClient(app) as client:
        client.get("/api/snapshot")
        response = client.post("/api/scenes/s-movie/run", json={})
        assert response.status_code == 200 and response.json() == {"ok": True, "message": "场景已执行"}
        assert state.run_scene_calls == [("s-movie", "h1")]
        # 成功后清缓存：下次读取是新鲜的
        assert state.homes_calls == 1
        client.get("/api/snapshot")
        assert state.homes_calls == 2

        response = client.post("/api/scenes/s-custom/run")
        assert response.status_code == 200
        assert state.run_scene_calls[-1] == ("s-custom", "h2")

        state.run_scene_result = False
        response = client.post("/api/scenes/s-morning/run")
        assert response.status_code == 502 and error_code(response) == "SCENE_FAILED"
        state.run_scene_result = True

        state.run_scene_error = APIError(-704042011, "设备离线")
        response = client.post("/api/scenes/s-morning/run")
        assert response.status_code == 502 and error_code(response) == "MIJIA_ERROR"
        assert client.get("/api/status").json()["mode"] == "real"
        state.run_scene_error = None

        state.run_scene_error = LoginError(-1, "刷新Token失败，请重新登录")
        response = client.post("/api/scenes/s-morning/run")
        assert response.status_code == 401 and error_code(response) == "AUTH_REQUIRED"
        assert client.get("/api/status").json()["mode"] == "welcome"


def test_real_scene_unknown_and_without_cache(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    with TestClient(app) as client:
        # 没有快照缓存：按 scene_id 拉场景列表找到 home_id 再执行
        response = client.post("/api/scenes/s-morning/run")
        assert response.status_code == 200 and state.run_scene_calls == [("s-morning", "h1")]
        assert state.scenes_calls == 1
        # 未知场景 -> 404 SCENE_NOT_FOUND
        response = client.post("/api/scenes/nope/run")
        assert response.status_code == 404 and error_code(response) == "SCENE_NOT_FOUND"
        assert state.scenes_calls == 2
        assert state.run_scene_calls == [("s-morning", "h1")]
        # 场景列表获取失败（非认证）-> 502 MIJIA_ERROR 而不是 404
        state.scenes_error = RuntimeError("list failed")
        response = client.post("/api/scenes/nope/run")
        assert response.status_code == 502 and error_code(response) == "MIJIA_ERROR"


# ---------------------------------------------------------------------------
# 会话 / 认证生命周期
# ---------------------------------------------------------------------------


def test_logout_removes_auth_file_and_clears_state(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    auth_path = tmp_path / "data" / "auth.json"
    with TestClient(app) as client:
        assert client.get("/api/snapshot").status_code == 200
        response = client.post("/api/auth/logout", json={})
        assert response.status_code == 200
        body = response.json()
        assert body["mode"] == "welcome" and body["authenticated"] is False and body["account"] is None
        assert not auth_path.exists(), "logout 必须删除 auth.json"
        assert client.get("/api/snapshot").status_code == 409
        assert client.post("/api/devices/did-light-1/control", json={"capability": "power", "value": True}).status_code == 409
        assert client.post("/api/scenes/s-morning/run").status_code == 409
        assert service._api is None and service._snapshot_cache is None
        # 幂等
        again = client.post("/api/auth/logout")
        assert again.status_code == 200 and again.json()["mode"] == "welcome"
        assert state.available_calls == 1  # 只有启动时那一次


def test_leave_real_keeps_credentials_and_refreshed_qr_returns_to_real(tmp_path):
    app, service, state, specs = real_env(tmp_path)
    auth_path = tmp_path / "data" / "auth.json"
    with TestClient(app) as client:
        assert client.get("/api/snapshot").status_code == 200
        response = client.post("/api/session/leave", json={})
        assert response.status_code == 200
        body = response.json()
        assert body["mode"] == "welcome" and body["authenticated"] is True
        assert body["account"] == {"nickname": "测试账号", "userId": "10001"}
        assert auth_path.exists()
        assert client.get("/api/snapshot").status_code == 409

        state.qr_queue.append({"refreshed": True})
        response = client.post("/api/auth/qr", json={})
        assert response.status_code == 200
        qr = response.json()
        assert qr["status"] == "authenticated" and qr["sessionId"] is None and qr["qrSvg"] is None
        assert qr["expiresInSeconds"] == 0 and qr["message"]
        assert state.qr_calls == 1
        status = client.get("/api/status").json()
        assert status["mode"] == "real" and status["authenticated"] is True
        assert client.get("/api/snapshot").status_code == 200


def test_real_snapshot_after_cache_expiry_refetches_and_account_stays(tmp_path):
    clock = FakeClock(5000.0)
    app, service, state, specs = real_env(tmp_path, clock=clock)
    with TestClient(app) as client:
        first = client.get("/api/snapshot").json()
        state.props[("did-light-1", 2, 2)] = 77
        clock.advance(15.5)
        second = client.get("/api/snapshot").json()
        assert state.homes_calls == 2
        assert by_id(first)["did-light-1"]["state"]["brightness"] == 42
        assert by_id(second)["did-light-1"]["state"]["brightness"] == 77
        assert client.get("/api/status").json()["account"]["nickname"] == "测试账号"


def test_concurrent_api_calls_are_serialized_by_service_lock(tmp_path, monkeypatch):
    """所有主 api 调用在服务锁内串行：并发的 refresh=true 快照不会重叠调用 get_homes_list。"""
    from tests.helpers import FakeMijiaAPI

    original = FakeMijiaAPI.get_homes_list
    guard = threading.Lock()
    stats = {"active": 0, "max_active": 0, "calls": 0}

    def slow_homes(self):
        with guard:
            stats["active"] += 1
            stats["calls"] += 1
            stats["max_active"] = max(stats["max_active"], stats["active"])
        try:
            time.sleep(0.03)
            return original(self)
        finally:
            with guard:
                stats["active"] -= 1

    monkeypatch.setattr(FakeMijiaAPI, "get_homes_list", slow_homes)
    app, service, state, specs = real_env(tmp_path)
    results: list[str] = []
    errors: list[BaseException] = []

    def worker() -> None:
        try:
            results.append(service.get_snapshot(refresh=True)["mode"])
        except BaseException as exc:  # pragma: no cover - 失败时帮助定位
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert not errors, errors
    assert results == ["real"] * 4
    assert stats["calls"] == 4
    assert stats["max_active"] == 1, "主 api 调用不得并发（应被服务锁串行化）"
    assert state.homes_calls == 4


def test_real_device_insights_use_statistics_and_degrade_gracefully(tmp_path, monkeypatch):
    from tests.helpers import FakeMijiaAPI

    stat_calls: list[dict] = []
    now = int(time.time())

    def fake_statistics(self, data):
        stat_calls.append(dict(data))
        did, key, data_type = data["did"], data["key"], data["data_type"]
        if did == "did-sensor-1" and data_type == "stat_hour_v3":
            if key == "2.7":
                return [{"time": now - 7200, "value": "[24.2]"}, {"time": now - 3600, "value": "[25.0]"}]
            if key == "2.8":
                return [{"time": now - 7200, "value": "[52]"}, {"time": now - 3600, "value": "[55]"}]
        return []

    monkeypatch.setattr(FakeMijiaAPI, "get_statistics", fake_statistics, raising=False)
    app, service, state, specs = real_env(tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/snapshot").status_code == 200
        response = client.get("/api/devices/did-sensor-1/insights")
        assert response.status_code == 200
        body = response.json()
        assert body["source"] == "mijia" and body["deviceId"] == "did-sensor-1"
        # 温湿度历史使用 stat_hour_v3 与规格里的 (siid, piid) 作为 key
        temp_keys = {(call["data_type"], call["key"]) for call in stat_calls if call["did"] == "did-sensor-1"}
        assert ("stat_hour_v3", "2.7") in temp_keys and ("stat_hour_v3", "2.8") in temp_keys
        assert body["temperature"]["available"] is True and len(body["temperature"]["points"]) == 2
        assert body["temperature"]["points"][-1]["value"] == 25.0 and body["temperature"]["unit"] == "°C"
        assert body["humidity"]["available"] is True and len(body["humidity"]["points"]) == 2
        assert body["humidity"]["current"] == 55
        # 温湿度计没有 power-consumption 规格，不应伪造用电数据
        assert body["energy"]["available"] is False and body["energy"]["daily"] == []
        assert body["energy"]["message"]

        # 统计接口异常时仍然返回 200，当前读数与说明保留
        def broken_statistics(self, data):
            raise RuntimeError("statistics unavailable")

        monkeypatch.setattr(FakeMijiaAPI, "get_statistics", broken_statistics, raising=False)
        response = client.get("/api/devices/did-sensor-1/insights")
        assert response.status_code == 200
        degraded = response.json()
        assert degraded["temperature"]["available"] is False
        assert degraded["temperature"]["points"] == [] and degraded["temperature"]["current"] == 23.4
        assert degraded["temperature"]["message"]
        assert degraded["humidity"]["available"] is False

        # 未知设备返回统一的 404 错误结构
        missing = client.get("/api/devices/no-such-device/insights")
        assert missing.status_code == 404 and error_code(missing) == "DEVICE_NOT_FOUND"


def test_real_plug_uses_verified_energy_scale_and_ignores_raw_energy_or_self_temperature(tmp_path, monkeypatch):
    from tests.helpers import FakeApiState, FakeMijiaAPI, FakeSpecClient, all_specs

    spec_plug = "urn:miot-spec-v2:device:outlet:0000A002:test-plug:1"
    plug_spec = make_spec(
        "outlet",
        service(2, "switch", [prop(1, "on", "bool", ("read", "write"))]),
        service(11, "power-consumption", [
            prop(1, "power-consumption", "uint16", ("read",), **{"value-range": [0, 65535, 1]}),
            prop(2, "electric-power", "float", ("read",), unit="watt", **{"value-range": [0, 10000, 1]}),
        ]),
        # 插座自检温度，不能当作室内温度。
        service(12, "on-off-count", [prop(2, "temperature", "uint8", ("read",), unit="celsius")]),
    )
    state = FakeApiState()
    for did, name, model in (
        ("did-plug-1", "Mijia Smart Plug 3", "cuco.plug.v3"),
        ("did-plug-other", "另外的计量插座", "other.plug.v9"),
    ):
        state.devices.append({
            "did": did, "name": name, "model": model, "spec_type": spec_plug,
            "home_id": "h1", "isOnline": True,
        })
        state.homes[0]["roomlist"][1]["dids"].append(did)
        state.props.update({
            (did, 2, 1): True, (did, 11, 1): 1, (did, 11, 2): 2, (did, 12, 2): 38,
        })
    specs = dict(all_specs())
    specs[spec_plug] = plug_spec
    now = int(time.time())
    stat_calls: list[dict] = []

    def fake_statistics(self, data):
        stat_calls.append(dict(data))
        if data["did"] == "did-plug-1" and data["key"] == "11.1" and data["data_type"] == "stat_day_v3":
            # cuco.plug.v3 原始统计值要 ×0.01：25→0.25 kWh，7→0.07 kWh。
            return [
                {"time": now - 86400, "value": "[25]"},
                {"time": now - 3600, "value": "[7]"},
            ]
        return []

    monkeypatch.setattr(FakeMijiaAPI, "get_statistics", fake_statistics, raising=False)
    app, _service, _state, _specs = real_env(tmp_path, state=state, specs=FakeSpecClient(specs))
    with TestClient(app) as client:
        snapshot = client.get("/api/snapshot").json()
        devices = by_id(snapshot)
        plug = devices["did-plug-1"]
        # 官方英文产品名转为中文；不再把 power-consumption 原始值 1 和自检温度 38 放入 state。
        assert plug["name"] == "米家智能插座3"
        assert plug["state"] == {"power": True, "powerW": 2}

        response = client.get("/api/devices/did-plug-1/insights")
        assert response.status_code == 200
        body = response.json()
        energy = body["energy"]
        assert energy["available"] is True
        assert energy["currentPowerW"] == 2
        assert energy["totalKwh"] is None, "未核对的累计口径不展示"
        assert energy["weekKwh"] == pytest.approx(0.32)
        assert sum(day["kwh"] for day in energy["daily"]) == pytest.approx(0.32)
        assert all(day["kwh"] < 1 for day in energy["daily"])
        assert any(
            call["did"] == "did-plug-1" and call["key"] == "11.1" and call["data_type"] == "stat_day_v3"
            for call in stat_calls
        )
        # on-off-count 的自检温度不是环境读数，不应返回 temperature / humidity 历史。
        assert body["temperature"] is None and body["humidity"] is None

        # 未收录型号：不调用统计、不猜倍率，保留当前功率并明确说明。
        other_response = client.get("/api/devices/did-plug-other/insights")
        assert other_response.status_code == 200
        other = other_response.json()["energy"]
        assert other["available"] is False and other["daily"] == []
        assert other["currentPowerW"] == 2 and other["totalKwh"] is None
        assert "尚未核对" in other["message"]
        assert not any(call["did"] == "did-plug-other" for call in stat_calls)

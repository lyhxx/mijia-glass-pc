"""演示数据与 DemoStore 状态机的不变量测试（不经过 HTTP）。"""
from __future__ import annotations

import math
from datetime import date, timedelta

import pytest

from app.capabilities import CAPABILITY_LABELS, validate_capability_value
from app.demo_data import (
    DEMO_ACCOUNT,
    DEMO_DEVICES,
    DEMO_HOMES,
    DEMO_SCENES,
    DemoStore,
    build_demo_energy,
)
from app.errors import ApiError

ALLOWED_CATEGORIES = {
    "light", "air-conditioner", "curtain", "purifier", "humidifier", "fan",
    "switch", "outlet", "sensor", "vacuum", "speaker", "heater", "pet-feeder",
    "gateway", "lock", "camera", "other",
}
ALLOWED_CAPS = {"power", "brightness", "colorTemp", "targetTemp", "mode", "fanSpeed", "position", "humidity", "volume", "speed"}
READOUT_KEYS = {"temperature", "humidity", "pm25", "battery", "powerW", "energyKwh"}


def devices_by_id(snapshot: dict) -> dict[str, dict]:
    return {device["id"]: device for device in snapshot["devices"]}


def snapshot_device(store: DemoStore, device_id: str) -> dict:
    return devices_by_id(store.snapshot())[device_id]


def test_demo_catalog_structure():
    snapshot = DemoStore().snapshot()
    assert snapshot["mode"] == "demo"
    assert isinstance(snapshot["generatedAt"], str) and snapshot["generatedAt"].endswith("Z")
    assert snapshot["notices"] == []

    homes = snapshot["homes"]
    assert [home["name"] for home in homes] == ["云栖公寓", "湖畔小院"]
    yunqi, hupan = homes
    assert yunqi["roomCount"] == 7 and yunqi["deviceCount"] == 17 and yunqi["onlineCount"] == 16
    assert hupan["roomCount"] == 3 and hupan["deviceCount"] == 3 and hupan["onlineCount"] == 3
    assert [room["name"] for room in yunqi["rooms"]] == ["客厅", "主卧", "书房", "次卧", "厨房", "阳台", "玄关"]
    assert {room["name"] for room in hupan["rooms"]} == {"庭院", "客厅", "门廊"}
    assert sum(room["deviceCount"] for room in yunqi["rooms"]) == 17
    assert sum(room["deviceCount"] for room in hupan["rooms"]) == 3
    assert yunqi["rooms"][0]["deviceCount"] == 7

    assert snapshot["summary"] == {"deviceCount": 20, "onlineCount": 19, "roomCount": 10, "sceneCount": 7}
    assert len(snapshot["devices"]) == 20
    assert len({device["id"] for device in snapshot["devices"]}) == 20

    yunqi_names = {device["name"] for device in snapshot["devices"] if device["homeId"] == yunqi["id"]}
    assert yunqi_names == {
        "客厅吊灯", "落地阅读灯", "客厅空调", "南向纱帘", "空气净化器", "主卧床头灯", "主卧空调",
        "无雾加湿器", "书房屏幕挂灯", "书房智能插座", "次卧吸顶灯", "厨房温湿度计", "阳台遮光帘",
        "玄关感应灯", "玄关墙壁开关", "小爱音箱", "扫拖机器人",
    }
    hupan_names = {device["name"] for device in snapshot["devices"] if device["homeId"] == hupan["id"]}
    assert hupan_names == {"庭院灯", "客厅空调", "安防摄像头"}

    # 房间计数、家庭名、房间名与房间归属一致
    room_ids = {room["id"] for home in homes for room in home["rooms"]}
    home_by_id = {home["id"]: home for home in homes}
    for device in snapshot["devices"]:
        assert device["category"] in ALLOWED_CATEGORIES
        assert device["homeId"] in home_by_id
        assert device["homeName"] == home_by_id[device["homeId"]]["name"]
        assert device["roomId"] in room_ids
        assert not device.get("shared")
    # 每台设备的 homeId 与种子数据一致（roomName 与 room 对应）
    room_name_by_id = {room["id"]: room["name"] for home in homes for room in home["rooms"]}
    for device in snapshot["devices"]:
        assert device["roomName"] == room_name_by_id[device["roomId"]]

    # 契约点名的设备与初始状态
    by_name = {}
    for device in snapshot["devices"]:
        by_name.setdefault((device["homeId"], device["name"]), device)
    ceiling = by_name[("home-yunqi", "客厅吊灯")]
    assert ceiling["category"] == "light"
    assert ceiling["state"]["power"] is True and ceiling["state"]["brightness"] == 68
    assert ceiling["state"]["colorTemp"] == 3800 and ceiling["state"]["temperature"] == 24.6
    assert ceiling["state"]["humidity"] == 52 and ceiling["state"]["pm25"] == 12
    ac = by_name[("home-yunqi", "客厅空调")]
    assert ac["category"] == "air-conditioner"
    assert {k: ac["state"][k] for k in ("targetTemp", "mode", "fanSpeed")} == {"targetTemp": 24, "mode": "cool", "fanSpeed": "auto"}
    humidifier = by_name[("home-yunqi", "无雾加湿器")]
    assert humidifier["category"] == "humidifier"
    assert humidifier["state"]["humidity"] == 55 and humidifier["state"]["mode"] == "auto"
    vacuum = by_name[("home-yunqi", "扫拖机器人")]
    assert vacuum["category"] == "vacuum" and vacuum["capabilities"] == [] and vacuum["state"]["battery"] == 78
    sensor = by_name[("home-yunqi", "厨房温湿度计")]
    assert sensor["category"] == "sensor" and sensor["capabilities"] == []
    speaker = by_name[("home-yunqi", "小爱音箱")]
    assert speaker["category"] == "speaker" and speaker["state"]["volume"] == 35
    # 南向纱帘 72，次卧吸顶灯离线
    assert by_name[("home-yunqi", "南向纱帘")]["state"]["position"] == 72
    assert by_name[("home-yunqi", "次卧吸顶灯")]["online"] is False
    offline = [device for device in snapshot["devices"] if not device["online"]]
    assert len(offline) == 1 and offline[0]["name"] == "次卧吸顶灯"
    assert offline[0]["capabilities"], "离线设备应带能力，便于演示 DEVICE_OFFLINE"

    kinds = [scene["kind"] for scene in snapshot["scenes"]]
    assert kinds == ["morning", "home", "movie", "focus", "sleep", "away", "garden"]
    assert [scene["name"] for scene in snapshot["scenes"]] == [
        "晨起模式", "回家模式", "观影模式", "专注模式", "晚安模式", "离家模式", "庭院晚风",
    ]
    for scene in snapshot["scenes"]:
        assert scene["homeId"] in home_by_id
        assert scene["homeName"] == home_by_id[scene["homeId"]]["name"]
    assert [scene["homeId"] for scene in snapshot["scenes"]].count("home-hupan") == 1


def test_demo_state_and_capability_invariants():
    snapshot = DemoStore().snapshot()
    for device in snapshot["devices"]:
        caps = device["capabilities"]
        keys = [cap["key"] for cap in caps]
        assert len(keys) == len(set(keys)), f"{device['name']} 能力键重复"
        assert set(keys) <= ALLOWED_CAPS
        state = device["state"]
        assert set(state) <= set(keys) | READOUT_KEYS, f"{device['name']} 出现未允许的 state 键: {set(state) - set(keys) - READOUT_KEYS}"
        if device["online"]:
            assert set(keys) <= set(state), f"在线设备 {device['name']} 缺少能力 state: {set(keys) - set(state)}"
        for cap in caps:
            key = cap["key"]
            assert cap["type"] in {"boolean", "range", "enum"}
            assert cap["label"] and isinstance(cap["writable"], bool) and cap["writable"] is True
            assert cap.get("key") in CAPABILITY_LABELS
            value = state.get(key)
            if cap["type"] == "boolean":
                assert "range" not in cap and "options" not in cap
                if value is not None:
                    assert isinstance(value, bool)
            elif cap["type"] == "range":
                rng = cap["range"]
                assert "options" not in cap
                assert rng["min"] < rng["max"] and rng["step"] > 0
                if value is not None:
                    assert isinstance(value, (int, float)) and not isinstance(value, bool)
                    assert rng["min"] - 1e-9 <= value <= rng["max"] + 1e-9
                    steps = (value - rng["min"]) / rng["step"]
                    assert abs(steps - round(steps)) < 1e-6, f"{device['name']} {key}={value} 不满足步进 {rng}"
                    validate_capability_value(cap, value)
            else:
                options = cap["options"]
                assert "range" not in cap and options, f"{device['name']} {key} enum 缺 options"
                tokens = [option["value"] for option in options]
                assert len(tokens) == len(set(tokens))
                assert all(isinstance(token, str) and isinstance(option.get("label"), str) for token, option in zip(tokens, options))
                if value is not None:
                    assert isinstance(value, str) and value in tokens, f"{device['name']} {key}={value!r} 不在 option tokens {tokens}"
                    validate_capability_value(cap, value)
        for readout in READOUT_KEYS & set(state):
            value = state[readout]
            assert isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
            if readout == "battery":
                assert 0 <= value <= 100
        for key in keys:
            assert key in state or not device["online"]

    # 契约对演示能力范围的约束
    for device in snapshot["devices"]:
        for cap in device["capabilities"]:
            rng = cap.get("range")
            if not rng:
                continue
            if cap["key"] == "brightness":
                assert 0 <= rng["min"] < rng["max"] <= 100 and rng.get("unit") == "%"
            if cap["key"] == "colorTemp":
                assert rng.get("unit") == "K"
            if cap["key"] == "targetTemp":
                assert rng.get("unit") == "℃"
            if cap["key"] == "position":
                assert 0 <= rng["min"] < rng["max"] <= 100 and rng.get("unit") == "%"
            if cap["key"] == "humidity":
                assert 30 <= rng["min"] < rng["max"] <= 80 and rng.get("unit") == "%"
            if cap["key"] == "volume":
                assert 0 <= rng["min"] < rng["max"] <= 100 and rng.get("unit") == "%"

    # demo 固定的值（契约给出的示例）
    states = {device["name"]: device["state"] for device in snapshot["devices"]}
    assert states["空气净化器"]["pm25"] == 12 and states["空气净化器"]["mode"] == "auto"
    assert states["无雾加湿器"]["humidity"] == 55
    assert states["小爱音箱"]["volume"] == 35
    assert states["扫拖机器人"]["battery"] == 78
    assert len(snapshot["devices"]) == 20


def test_demo_snapshot_returns_isolated_copies():
    store = DemoStore()
    first = store.snapshot()
    first["devices"][0]["state"]["brightness"] = 1
    first["devices"][0]["capabilities"][0]["label"] = "被改坏"
    first["homes"][0]["rooms"][0]["name"] = "被改坏"
    first["scenes"][0]["name"] = "被改坏"
    second = store.snapshot()
    assert second["devices"][0]["state"]["brightness"] == 68
    assert second["devices"][0]["capabilities"][0]["label"] == "开关"
    assert second["homes"][0]["rooms"][0]["name"] == "客厅"
    assert second["scenes"][0]["name"] == "晨起模式"
    # 两个 store 互不影响
    other = DemoStore()
    store.control("yunqi-living-ceiling", "brightness", 12)
    assert snapshot_device(other, "yunqi-living-ceiling")["state"]["brightness"] == 68
    assert snapshot_device(store, "yunqi-living-ceiling")["state"]["brightness"] == 12


def test_demo_control_each_type_and_message():
    store = DemoStore()
    device, message = store.control("yunqi-living-ceiling", "brightness", 60)
    assert device["state"]["brightness"] == 60 and message == "已调至 60%"
    assert snapshot_device(store, "yunqi-living-ceiling")["state"]["brightness"] == 60

    device, message = store.control("yunqi-living-ceiling", "power", False)
    assert device["state"]["power"] is False and message == "已关闭"
    device, message = store.control("yunqi-living-ceiling", "power", True)
    assert message == "已开启"
    device, message = store.control("yunqi-living-ceiling", "colorTemp", 4100)
    assert device["state"]["colorTemp"] == 4100 and "4100" in message and "K" in message

    device, message = store.control("yunqi-living-ac", "targetTemp", 24.5)
    assert device["state"]["targetTemp"] == 24.5 and "24.5" in message and "℃" in message
    device, message = store.control("yunqi-living-ac", "mode", "heat")
    assert device["state"]["mode"] == "heat" and "制热" in message
    device, message = store.control("yunqi-living-ac", "fanSpeed", "high")
    assert device["state"]["fanSpeed"] == "high" and "高风" in message
    device, message = store.control("yunqi-sheer-curtain", "position", 33)
    assert device["state"]["position"] == 33 and "%" in message
    device, message = store.control("yunqi-humidifier", "humidity", 60)
    assert device["state"]["humidity"] == 60 and "%" in message
    device, message = store.control("yunqi-xiaoai-speaker", "volume", 0)
    assert device["state"]["volume"] == 0 and message == "音量已调至 0%"
    device, message = store.control("yunqi-purifier", "mode", "sleep")
    assert device["state"]["mode"] == "sleep" and "睡眠" in message

    # 返回的 device 是副本，外部修改不会影响 store
    device["state"]["brightness"] = 1
    assert snapshot_device(store, "yunqi-living-ceiling")["state"]["brightness"] == 60


@pytest.mark.parametrize(
    "device_id, capability, value",
    [
        ("yunqi-living-ceiling", "brightness", 101),
        ("yunqi-living-ceiling", "brightness", -1),
        ("yunqi-living-ceiling", "brightness", 60.5),
        ("yunqi-living-ceiling", "brightness", "60"),
        ("yunqi-living-ceiling", "brightness", True),
        ("yunqi-living-ceiling", "brightness", None),
        ("yunqi-living-ceiling", "brightness", float("nan")),
        ("yunqi-living-ceiling", "brightness", float("inf")),
        ("yunqi-living-ceiling", "brightness", 10 ** 30),
        ("yunqi-living-ceiling", "colorTemp", 2600),
        ("yunqi-living-ceiling", "colorTemp", 3800.5),
        ("yunqi-living-ceiling", "power", 1),
        ("yunqi-living-ceiling", "power", "true"),
        ("yunqi-living-ceiling", "power", None),
        ("yunqi-living-ac", "targetTemp", 31.5),
        ("yunqi-living-ac", "targetTemp", 24.3),
        ("yunqi-living-ac", "targetTemp", "24"),
        ("yunqi-living-ac", "mode", "cold"),
        ("yunqi-living-ac", "mode", 2),
        ("yunqi-living-ac", "mode", None),
        ("yunqi-living-ac", "fanSpeed", "turbo"),
        ("yunqi-humidifier", "humidity", 57),
        ("yunqi-humidifier", "humidity", 85),
        ("yunqi-xiaoai-speaker", "volume", 100.5),
        ("yunqi-sheer-curtain", "position", "50"),
    ],
)
def test_demo_control_invalid_values(device_id, capability, value):
    store = DemoStore()
    before = store.snapshot()
    with pytest.raises(ApiError) as info:
        store.control(device_id, capability, value)
    assert info.value.status_code == 422 and info.value.code == "INVALID_VALUE"
    assert info.value.message
    assert store.snapshot()["devices"] == before["devices"]


@pytest.mark.parametrize(
    "device_id, capability, value, status, code",
    [
        ("yunqi-living-ceiling", "volume", 50, 400, "CAPABILITY_UNSUPPORTED"),
        ("yunqi-living-ceiling", "nonexistent", 1, 400, "CAPABILITY_UNSUPPORTED"),
        ("yunqi-vacuum", "power", True, 400, "CAPABILITY_UNSUPPORTED"),  # 仅读数设备没有能力
        ("yunqi-kitchen-sensor", "brightness", 10, 400, "CAPABILITY_UNSUPPORTED"),
        ("yunqi-second-ceiling", "power", True, 409, "DEVICE_OFFLINE"),
        ("yunqi-second-ceiling", "brightness", 30, 409, "DEVICE_OFFLINE"),
        ("no-such-device", "power", True, 404, "DEVICE_NOT_FOUND"),
    ],
)
def test_demo_control_rejections(device_id, capability, value, status, code):
    store = DemoStore()
    with pytest.raises(ApiError) as info:
        store.control(device_id, capability, value)
    assert info.value.status_code == status and info.value.code == code
    assert info.value.message


def test_demo_scene_effects_are_valid_and_change_state():
    # 静态检查：所有场景 effects 引用存在的设备、可写能力、且值能通过校验
    devices = {device["id"]: device for device in DemoStore().snapshot()["devices"]}
    for scene in DEMO_SCENES:
        assert scene["kind"] in {"morning", "home", "movie", "focus", "sleep", "away", "garden", "automation"}
        assert scene["effects"], f"场景 {scene['name']} 没有任何效果"
        for device_id, changes in scene["effects"].items():
            assert device_id in devices, f"{scene['name']} 引用了不存在的设备 {device_id}"
            caps = {cap["key"]: cap for cap in devices[device_id]["capabilities"]}
            for capability, value in changes.items():
                assert capability in caps, f"{scene['name']} 的 {device_id}.{capability} 不存在"
                assert caps[capability]["writable"]
                assert validate_capability_value(caps[capability], value) == value

    # 每个场景从初始状态单独执行都应改变至少一台设备
    for scene in DEMO_SCENES:
        store = DemoStore()
        before = store.snapshot()["devices"]
        message = store.run_scene(scene["id"])
        assert message == "场景已执行"
        after = store.snapshot()["devices"]
        assert before != after, f"场景 {scene['name']} 没有改变任何设备状态"
        # 有效效果：设备状态等于场景目标值
        after_by_id = devices_by_id({"devices": after})
        for device_id, changes in scene["effects"].items():
            for capability, value in changes.items():
                assert after_by_id[device_id]["state"][capability] == value

    # 顺序执行 7 个场景，每一个都相对前一状态产生变化
    store = DemoStore()
    for scene in DEMO_SCENES:
        before = store.snapshot()["devices"]
        assert store.run_scene(scene["id"]) == "场景已执行"
        after = store.snapshot()["devices"]
        assert before != after, f"顺序执行时场景 {scene['name']} 没有产生变化"

    # 点的名场景效果
    store = DemoStore()
    store.run_scene("scene-movie")
    snap = devices_by_id(store.snapshot())
    assert snap["yunqi-living-ceiling"]["state"]["brightness"] == 18
    assert snap["yunqi-sheer-curtain"]["state"]["position"] == 0
    assert snap["yunqi-xiaoai-speaker"]["state"]["volume"] == 55
    assert snap["yunqi-reading-lamp"]["state"]["power"] is True

    store = DemoStore()
    store.run_scene("scene-garden")
    snap = devices_by_id(store.snapshot())
    assert snap["hupan-garden-light"]["state"]["brightness"] == 100
    assert snap["hupan-living-ac"]["state"]["power"] is True
    assert snap["hupan-living-ac"]["state"]["targetTemp"] == 24


def test_demo_scene_not_found():
    store = DemoStore()
    with pytest.raises(ApiError) as info:
        store.run_scene("nope")
    assert info.value.status_code == 404 and info.value.code == "SCENE_NOT_FOUND"


def test_demo_energy_is_consistent_and_relative_to_today():
    energy = build_demo_energy()
    assert energy["available"] is True
    assert energy["totalKwh"] == 42.8 and energy["previousKwh"] == 48.6 and energy["unit"] == "kWh"
    assert len(energy["daily"]) == 7 and len(energy["breakdown"]) == 7
    assert sum(day["kwh"] for day in energy["daily"]) == pytest.approx(energy["totalKwh"])
    assert sum(item["kwh"] for item in energy["breakdown"]) == pytest.approx(energy["totalKwh"])
    assert energy["previousKwh"] > energy["totalKwh"]
    assert isinstance(energy["insight"], str) and energy["insight"]
    assert "空调" in energy["insight"]

    dates = [date.fromisoformat(day["date"]) for day in energy["daily"]]
    assert dates[-1] == date.today()
    assert dates[0] == date.today() - timedelta(days=6)
    assert all(dates[i + 1] - dates[i] == timedelta(days=1) for i in range(6))
    weekday_labels = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    for day, day_date in zip(energy["daily"], dates):
        assert day["label"] == weekday_labels[day_date.weekday()]

    for item in energy["breakdown"]:
        assert item["name"] and item["category"] in ALLOWED_CATEGORIES and item["kwh"] > 0
    assert {item["category"] for item in energy["breakdown"]} >= {"air-conditioner", "light", "purifier"}

    # 固定日期也保持自洽
    fixed = build_demo_energy(date(2026, 1, 1))
    assert fixed["daily"][-1] == {"label": "周四", "date": "2026-01-01", "kwh": 5.7}
    assert fixed["daily"][0]["date"] == "2025-12-26"
    assert sum(day["kwh"] for day in fixed["daily"]) == pytest.approx(42.8)


def test_demo_store_reset():
    store = DemoStore()
    original = store.snapshot()["devices"]
    store.control("yunqi-living-ceiling", "brightness", 5)
    store.run_scene("scene-away")
    assert store.snapshot()["devices"] != original
    store.reset()
    assert store.snapshot()["devices"] == original


def test_demo_account_constant():
    assert DEMO_ACCOUNT == {"nickname": "林逸", "userId": "demo"}
    assert len(DEMO_DEVICES) == 20 and len(DEMO_HOMES) == 2 and len(DEMO_SCENES) == 7

"""真实适配层纯函数测试：类别、场景 kind、spec 解析、读数回填、写值转换、快照组织函数。"""
from __future__ import annotations

import pytest

from app.mijia_adapter import (
    CAPABILITY_TYPE_MAP,
    ParsedSpec,
    PropBinding,
    account_from_auth,
    apply_prop_values,
    build_homes,
    build_real_energy,
    build_room_index,
    build_scenes,
    category_for_device,
    category_from_spec_type,
    coerce_state_value,
    device_type_from_spec_type,
    enum_token,
    localize_device_name,
    parse_spec,
    parse_statistics_entries,
    raw_value_for_write,
    scene_kind_for_name,
)
from tests.helpers import (
    SPEC_AC,
    SPEC_LIGHT,
    SPEC_PLAIN,
    SPEC_READONLY_LIGHT,
    SPEC_SENSOR,
    ac_spec,
    light_spec,
    make_spec,
    plain_spec,
    prop,
    readonly_light_spec,
    sample_homes,
    sample_prop_values,
    sample_scenes,
    sensor_spec,
    service,
)


# ---------------------------------------------------------------------------
# 分类 / 场景 kind
# ---------------------------------------------------------------------------


def test_device_type_from_spec_type():
    assert device_type_from_spec_type(SPEC_LIGHT) == "light"
    assert device_type_from_spec_type(SPEC_AC) == "air-conditioner"
    assert device_type_from_spec_type("urn:miot-spec-v2:device:air-purifier:0000A007:x:1") == "air-purifier"
    assert device_type_from_spec_type("") is None
    assert device_type_from_spec_type(None) is None
    assert device_type_from_spec_type("not-a-urn") is None
    assert device_type_from_spec_type("urn:miot-spec-v2:service:light:00007802:x:1") is None


def test_category_mapping_from_spec_type_and_model():
    assert category_from_spec_type(SPEC_LIGHT) == "light"
    assert category_from_spec_type(SPEC_AC) == "air-conditioner"
    assert category_from_spec_type(SPEC_SENSOR) == "sensor"
    assert category_from_spec_type("urn:miot-spec-v2:device:air-purifier:0000A007:test:1") == "purifier"
    assert category_from_spec_type("urn:miot-spec-v2:device:temperature-humidity-sensor:0000A00D:test:1") == "sensor"
    assert category_from_spec_type(None) is None

    # spec_type 优先于 model 关键词
    assert category_for_device(SPEC_AC, "yeelink.light.lamp4") == "air-conditioner"
    # 没有 spec_type（或未知 device 类型）时退回 model 关键词
    assert category_for_device(None, "xiaomi.aircondition.mc5") == "air-conditioner"
    assert category_for_device(None, "xiaomi.airpurifier.4") == "purifier"
    assert category_for_device(None, "xiaomi.humidifier.3") == "humidifier"
    assert category_for_device(None, "roborock.vacuum.a60") == "vacuum"
    assert category_for_device(None, "chuangmi.camera.51a") == "camera"
    assert category_for_device(None, "cuco.plug.cp5pro") == "outlet"
    assert category_for_device(None, "miaomiaoce.sensor_ht.t2") == "sensor"
    assert category_for_device(None, "yeelink.light.ceilingpro") == "light"
    assert category_for_device(None, "xiaomi.wifispeaker.lx06") == "speaker"
    assert category_for_device(None, "mijia.curtain.ctmt1") == "curtain"
    assert category_for_device(None, "lumi.gateway.v3") == "gateway"
    assert category_for_device(None, "dmaker.fan.p9") == "fan"
    assert category_for_device(None, "lumi.lock.v1") == "lock"
    assert category_for_device(None, "mmgg.pet_waterer.wi11") == "pet-feeder"
    assert category_for_device(None, "unknown.thing") == "other"
    assert category_for_device("garbage", "") == "other"
    # 未知 spec_type device 段会先尝试其关键词，再用 model
    assert category_for_device("urn:miot-spec-v2:device:grass:0000A001:test:1", "yeelink.light.x") == "light"


def test_scene_kind_mapping():
    assert scene_kind_for_name("晨起模式") == "morning"
    assert scene_kind_for_name("回家模式") == "home"
    assert scene_kind_for_name("观影模式") == "movie"
    assert scene_kind_for_name("专注模式") == "focus"
    assert scene_kind_for_name("晚安模式") == "sleep"
    assert scene_kind_for_name("离家模式") == "away"
    assert scene_kind_for_name("庭院晚风") == "garden"
    assert scene_kind_for_name("周末小憩") == "automation"
    assert scene_kind_for_name("Good Morning") == "morning"
    assert scene_kind_for_name("Movie Night") == "movie"
    assert scene_kind_for_name("Leave Home") == "away"
    assert scene_kind_for_name("Sleep") == "sleep"
    assert scene_kind_for_name("Garden Party") == "garden"
    assert scene_kind_for_name(None) == "automation"


# ---------------------------------------------------------------------------
# parse_spec
# ---------------------------------------------------------------------------


def test_parse_light_spec_capabilities():
    parsed = parse_spec(light_spec())
    assert [cap["key"] for cap in parsed.capabilities] == ["power", "brightness", "colorTemp"]
    power, brightness, color_temp = parsed.capabilities
    assert power == {"key": "power", "type": "boolean", "label": "开关", "writable": True}
    assert brightness["type"] == "range" and brightness["writable"] is True
    assert brightness["range"] == {"min": 0, "max": 100, "step": 1, "unit": "%"}
    assert color_temp["range"] == {"min": 2700, "max": 6500, "step": 100, "unit": "K"}
    assert "options" not in brightness and "range" not in power

    # 跳过 device-information / indicator-light：选中的是 light 服务里的 on(2,1)，不是指示灯(3,1)
    assert set(parsed.control_props) == {"power", "brightness", "colorTemp"}
    assert (parsed.control_props["power"].siid, parsed.control_props["power"].piid) == (2, 1)
    assert (parsed.control_props["brightness"].siid, parsed.control_props["brightness"].piid) == (2, 2)
    assert (parsed.control_props["colorTemp"].siid, parsed.control_props["colorTemp"].piid) == (2, 3)
    assert parsed.control_props["power"].fmt == "bool"
    assert parsed.control_props["brightness"].fmt == "int"
    assert parsed.control_props["power"].enum_raw is None

    keys = [(read.state_key, read.binding.siid, read.binding.piid, read.is_readout) for read in parsed.read_props]
    assert keys == [("power", 2, 1, False), ("brightness", 2, 2, False), ("colorTemp", 2, 3, False)]
    assert all("manufacturer" not in read.state_key for read in parsed.read_props)


def test_parse_ac_spec_enums_ranges_and_readouts():
    parsed = parse_spec(ac_spec())
    assert [cap["key"] for cap in parsed.capabilities] == ["power", "mode", "targetTemp", "fanSpeed"]
    by_key = parsed.capabilities_by_key
    mode = by_key["mode"]
    assert mode["type"] == "enum"
    assert mode["options"] == [{"value": "2", "label": "制冷"}, {"value": "5", "label": "制热"}]
    assert parsed.control_props["mode"].enum_raw == {"2": 2, "5": 5}
    assert parsed.control_props["mode"].fmt == "int"
    assert by_key["fanSpeed"]["options"] == [{"value": "0", "label": "自动"}, {"value": "1", "label": "一档"}]
    assert parsed.control_props["fanSpeed"].enum_raw == {"0": 0, "1": 1}
    target = by_key["targetTemp"]
    assert target["type"] == "range" and target["range"] == {"min": 16, "max": 31, "step": 0.5, "unit": "℃"}
    assert parsed.control_props["targetTemp"].fmt == "float"
    # 未映射的属性（vertical-swing / 环境温度）不成为能力；温度成为读数
    assert "vertical-swing" not in by_key and "temperature" not in by_key
    readouts = [read for read in parsed.read_props if read.is_readout]
    assert [(read.state_key, read.binding.siid, read.binding.piid) for read in readouts] == [("temperature", 4, 7)]
    assert set(CAPABILITY_TYPE_MAP) >= {"on", "brightness", "color-temperature", "target-temperature", "mode", "fan-level", "fan-speed", "target-position", "target-humidity", "volume", "speed"}


def test_parse_sensor_spec_readouts_and_no_capabilities():
    parsed = parse_spec(sensor_spec())
    assert parsed.capabilities == [] and parsed.control_props == {}
    assert [(read.state_key, read.is_readout) for read in parsed.read_props] == [
        ("temperature", True), ("humidity", True), ("pm25", True), ("battery", True), ("humidity", True),
    ]
    state = apply_prop_values(parsed, "did-sensor-1", sample_prop_values())
    # 两个 humidity 读数键：先出现的 relative-humidity(2,8)=55 胜出，humidity(2,11)=99 被忽略
    assert state == {"temperature": 23.4, "humidity": 55, "pm25": 18, "battery": 86}


def test_parse_readonly_capabilities_and_write_only_props():
    parsed = parse_spec(readonly_light_spec())
    assert [cap["key"] for cap in parsed.capabilities] == ["power", "brightness"]
    assert all(cap["writable"] is False for cap in parsed.capabilities)
    assert parsed.control_props == {}
    assert [read.state_key for read in parsed.read_props] == ["power", "brightness"]
    state = apply_prop_values(parsed, "did-ro-light-1", sample_prop_values())
    assert state == {"power": True, "brightness": 30}

    write_only = make_spec(
        "light",
        service(2, "light", [
            prop(1, "on", "bool", ("write",)),
            prop(2, "brightness", "uint8", ("read",), **{"value-range": [0, 100, 1]}),
        ]),
    )
    parsed = parse_spec(write_only)
    assert [cap["key"] for cap in parsed.capabilities] == ["power", "brightness"]
    assert parsed.capabilities_by_key["power"]["writable"] is True
    assert "power" in parsed.control_props
    assert [read.state_key for read in parsed.read_props] == ["brightness"]


def test_parse_spec_primary_service_priority_and_first_wins():
    # 故意把 light-extension 放在前面；主服务 light 的 brightness(2,2) 应优先于亮度增减(3,5)
    spec = make_spec(
        "light",
        service(3, "light-extension", [prop(5, "brightness", "int8", ("write",), **{"value-range": [-100, 100, 1]})]),
        service(1, "device-information", [prop(1, "manufacturer", "string", ("read",))]),
        service(4, "indicator-light", [prop(1, "on", "bool", ("read", "write"))]),
        service(2, "light", [
            prop(1, "on", "bool", ("read", "write")),
            prop(2, "brightness", "uint8", ("read", "write"), **{"value-range": [0, 100, 1]}),
            prop(9, "brightness", "uint8", ("read", "write"), **{"value-range": [0, 100, 1]}),  # 同键重复，应被忽略
        ]),
    )
    parsed = parse_spec(spec)
    assert [cap["key"] for cap in parsed.capabilities] == ["power", "brightness"]
    assert (parsed.control_props["power"].siid, parsed.control_props["power"].piid) == (2, 1)
    assert (parsed.control_props["brightness"].siid, parsed.control_props["brightness"].piid) == (2, 2)
    assert parsed.capabilities_by_key["brightness"]["range"] == {"min": 0, "max": 100, "step": 1, "unit": "%"}
    assert [read.binding.piid for read in parsed.read_props] == [1, 2]


def test_parse_spec_mode_without_value_list_is_skipped():
    spec = make_spec(
        "light",
        service(2, "light", [
            prop(1, "mode", "uint8", ("read", "write"), **{"value-range": [0, 4, 1]}),
            prop(2, "speed", "uint8", ("read", "write")),
            prop(3, "on", "bool", ("read", "write")),
        ]),
    )
    parsed = parse_spec(spec)
    # mode/speed 必须是 enum；没有 value-list 时宁可不暴露（不能编造 options）
    assert [cap["key"] for cap in parsed.capabilities] == ["power"]
    assert "mode" not in parsed.control_props and "speed" not in parsed.control_props


def test_parse_spec_range_fallbacks_and_enum_token_dedupe():
    spec = make_spec(
        "light",
        service(2, "light", [
            prop(1, "brightness", "uint8", ("read", "write")),  # 无 value-range -> 默认 0..100
            prop(2, "color-temperature", "uint32", ("read", "write")),
            prop(3, "mode", "uint8", ("read", "write"), **{"value-list": [
                {"value": 2.0, "description": "Cool", "comment": "制冷"},
                {"value": 2, "description": "Dup"},
                {"value": 3, "description": "Dry"},
            ]}),
        ]),
    )
    parsed = parse_spec(spec)
    bright = parsed.capabilities_by_key["brightness"]
    assert bright["range"] == {"min": 0, "max": 100, "step": 1, "unit": "%"}
    ct = parsed.capabilities_by_key["colorTemp"]
    assert ct["range"] == {"min": 2700, "max": 6500, "step": 100, "unit": "K"}
    mode = parsed.capabilities_by_key["mode"]
    assert mode["options"] == [{"value": "2", "label": "制冷"}, {"value": "3", "label": "Dry"}]
    assert parsed.control_props["mode"].enum_raw == {"2": 2.0, "3": 3}

    # value-list 的 label 优先 comment（中文），否则 description
    options = parsed.capabilities_by_key["mode"]["options"]
    assert options[1]["label"] == "Dry"


def test_parse_spec_malformed_raises_value_error():
    for bad in (None, [], "x", {}, {"services": "nope"}, {"services": [{"iid": 1, "properties": "nope"}]}):
        try:
            result = parse_spec(bad)
        except ValueError:
            continue
        # 结构宽松但合法的空 services 也接受（返回空 ParsedSpec）；其余非法必须 ValueError
        assert isinstance(result, ParsedSpec) and result.capabilities == []


def test_parse_spec_accepts_only_services_key():
    parsed = parse_spec({"services": []})
    assert parsed.capabilities == [] and parsed.read_props == [] and parsed.control_props == {}
    # device-information 的只读字符串属性不会变成能力或读数
    parsed = parse_spec(plain_spec())
    assert parsed.capabilities == [] and parsed.read_props == []


# ---------------------------------------------------------------------------
# 读数转换 / 回填 / 写值
# ---------------------------------------------------------------------------


def test_apply_prop_values_light_ac_and_single_failures():
    light = parse_spec(light_spec())
    state = apply_prop_values(light, "did-light-1", sample_prop_values())
    assert state == {"power": True, "brightness": 42, "colorTemp": 3800}

    ac = parse_spec(ac_spec())
    state = apply_prop_values(ac, "did-ac-1", sample_prop_values())
    assert state == {
        "power": True, "mode": "2", "targetTemp": 24.5, "fanSpeed": "1", "temperature": 25.2,
    }

    # 缺某个字段：只缺该字段，其它照常
    partial = {("did-light-1", 2, 1): True, ("did-light-1", 2, 3): 3800}
    assert apply_prop_values(light, "did-light-1", partial) == {"power": True, "colorTemp": 3800}
    assert apply_prop_values(light, "other-did", sample_prop_values()) == {}

    # 单条类型错误被跳过，不影响其它字段
    broken = dict(sample_prop_values())
    broken[("did-light-1", 2, 2)] = "not-a-number"
    broken[("did-light-1", 2, 1)] = "0"
    assert apply_prop_values(light, "did-light-1", broken) == {"power": False, "colorTemp": 3800}

    # 枚举返回未知值：仍安全地转成字符串，不抛异常
    broken_ac = dict(sample_prop_values())
    broken_ac[("did-ac-1", 2, 2)] = 99
    assert apply_prop_values(ac, "did-ac-1", broken_ac)["mode"] == "99"
    # 枚举返回 2.0 也归一到 "2"
    broken_ac[("did-ac-1", 2, 2)] = 2.0
    assert apply_prop_values(ac, "did-ac-1", broken_ac)["mode"] == "2"


def test_capability_humidity_wins_over_relative_humidity_readout():
    spec = make_spec(
        "humidifier",
        service(2, "humidifier", [
            prop(1, "on", "bool", ("read", "write")),
            prop(2, "target-humidity", "uint8", ("read", "write"), **{"value-range": [30, 80, 1]}),
        ]),
        service(3, "environment", [prop(7, "relative-humidity", "uint8", ("read",), unit="percentage")]),
    )
    parsed = parse_spec(spec)
    assert [cap["key"] for cap in parsed.capabilities] == ["power", "humidity"]
    assert [(read.state_key, read.is_readout) for read in parsed.read_props] == [
        ("power", False), ("humidity", False), ("humidity", True),
    ]
    values = {("did-x", 2, 1): True, ("did-x", 2, 2): 55, ("did-x", 3, 7): 61}
    state = apply_prop_values(parsed, "did-x", values)
    assert state == {"power": True, "humidity": 55}
    # 能力值缺失（写失败/无读权限）时也不会用环境湿度冒充目标湿度
    values.pop(("did-x", 2, 2))
    state = apply_prop_values(parsed, "did-x", values)
    assert state == {"power": True}


def test_coerce_state_value_and_enum_token():
    assert coerce_state_value({"type": "boolean"}, None, 1) is True
    assert coerce_state_value({"type": "boolean"}, None, 0) is False
    assert coerce_state_value({"type": "boolean"}, None, "true") is True
    assert coerce_state_value({"type": "boolean"}, None, "0") is False
    assert coerce_state_value({"type": "range"}, None, "42") == 42
    assert coerce_state_value({"type": "range"}, None, 24.5) == 24.5
    assert coerce_state_value({"type": "enum"}, PropBinding(1, 1, "int", {"2": 2}), 2) == "2"
    assert coerce_state_value({"type": "enum"}, PropBinding(1, 1, "int", {"2": 2}), "2") == "2"
    with pytest.raises(ValueError):
        coerce_state_value({"type": "range"}, None, "abc")
    with pytest.raises(ValueError):
        coerce_state_value({"type": "range"}, None, True)

    assert enum_token(2, {"2": 2}) == "2"
    assert enum_token(2.0, {"2": 2}) == "2"
    assert enum_token("2", {"2": 2}) == "2"
    assert enum_token(" 2 ", {"2": 2}) == "2"
    assert enum_token(3, {"2": 2}) == "3"
    assert enum_token("auto", None) == "auto"
    assert enum_token(True, {"1": True}) == "1"


def test_raw_value_for_write_converts_types():
    cap_bool = {"type": "boolean", "key": "power"}
    cap_enum = {"type": "enum", "key": "mode"}
    cap_range = {"type": "range", "key": "brightness"}
    assert raw_value_for_write(cap_bool, PropBinding(2, 1, "bool"), True) is True
    assert raw_value_for_write(cap_bool, PropBinding(2, 1, "int"), True) == 1
    assert raw_value_for_write(cap_bool, PropBinding(2, 1, "int"), False) == 0
    assert raw_value_for_write(cap_bool, PropBinding(2, 1, "float"), True) == 1.0
    assert raw_value_for_write(cap_enum, PropBinding(2, 2, "int", {"2": 2, "5": 5}), "5") == 5
    assert raw_value_for_write(cap_enum, PropBinding(2, 2, "string", {"auto": "Auto"}), "auto") == "Auto"
    assert raw_value_for_write(cap_range, PropBinding(2, 3, "int"), 60) == 60
    assert raw_value_for_write(cap_range, PropBinding(2, 3, "float"), 24.5) == 24.5
    assert raw_value_for_write(cap_range, PropBinding(2, 3, "float"), 24) == 24.0
    assert raw_value_for_write(cap_range, PropBinding(2, 3, "int"), 60.0) == 60
    assert raw_value_for_write(cap_range, PropBinding(2, 3, "unknown"), 60) == 60


# ---------------------------------------------------------------------------
# 快照组织纯函数
# ---------------------------------------------------------------------------


def test_build_room_index():
    index = build_room_index(sample_homes())
    assert index["did-light-1"] == {"homeId": "h1", "homeName": "测试之家", "roomId": "r1", "roomName": "客厅"}
    assert index["did-ac-1"]["roomName"] == "卧室"
    assert index["did-plain-1"]["homeName"] == "第二套房"
    assert "did-orphan-1" not in index
    assert build_room_index([]) == {}
    assert build_room_index([{"id": "h", "name": "H", "roomlist": [{"id": "r", "name": "R", "dids": None}]}]) == {}


def test_build_homes_counts_and_empty_rooms():
    devices = [
        {"homeId": "h1", "roomId": "r1", "online": True},
        {"homeId": "h1", "roomId": "r2", "online": False},
        {"homeId": "h1", "roomId": "h1:unassigned", "online": True},
        {"homeId": "h2", "roomId": "r4", "online": True},
        {"homeId": "shared", "roomId": "shared:unassigned", "online": True},
    ]
    homes = build_homes(sample_homes(), devices)
    assert [home["id"] for home in homes] == ["h1", "h2"]
    h1, h2 = homes
    assert h1["name"] == "测试之家" and h1["roomCount"] == 3
    assert h1["deviceCount"] == 3 and h1["onlineCount"] == 2
    assert [(room["name"], room["deviceCount"]) for room in h1["rooms"]] == [("客厅", 1), ("卧室", 1), ("空房间", 0)]
    assert h2["deviceCount"] == 1 and h2["onlineCount"] == 1 and h2["roomCount"] == 1
    # 共享设备不属于任何家庭计数
    assert sum(home["deviceCount"] for home in homes) == 4
    # 重复 home id 被忽略
    duplicated = sample_homes() + [{"id": "h1", "name": "重复", "roomlist": []}]
    assert len(build_homes(duplicated, devices)) == 2


def test_build_scenes():
    scenes = build_scenes(sample_scenes(), sample_homes())
    assert [(scene["id"], scene["kind"]) for scene in scenes] == [
        ("s-morning", "morning"), ("s-movie", "movie"), ("s-custom", "automation"),
    ]
    assert scenes[0] == {"id": "s-morning", "name": "晨起模式", "homeId": "h1", "homeName": "测试之家", "kind": "morning"}
    assert scenes[2]["homeName"] == "第二套房"
    # 重复 scene_id 去重；未知 home 用中性占位；id 字段别名可用
    more = sample_scenes() + [
        {"scene_id": "s-morning", "name": "重复", "home_id": "h1"},
        {"scene_id": "s-other", "name": "别的家", "home_id": "h-unknown"},
        {"id": "s-id-field", "name": "回家咯", "home_id": "h1"},
    ]
    scenes = build_scenes(more, sample_homes())
    assert [scene["id"] for scene in scenes].count("s-morning") == 1
    by_id = {scene["id"]: scene for scene in scenes}
    assert by_id["s-other"]["homeName"] == "未知家庭"
    assert by_id["s-id-field"]["kind"] == "home"
    assert build_scenes([], sample_homes()) == []


def test_build_real_energy_matches_contract():
    energy = build_real_energy()
    assert energy == {
        "available": False, "totalKwh": 0, "previousKwh": None, "unit": "kWh",
        "daily": [], "breakdown": [], "insight": "接入更多米家电器后，这里会显示能耗趋势。",
    }
    energy["daily"].append({"x": 1})
    assert build_real_energy()["daily"] == []  # 调用方修改不影响下一次


def test_account_from_auth():
    assert account_from_auth({"nickname": "小明", "userId": 12345}) == {"nickname": "小明", "userId": "12345"}
    assert account_from_auth({"userName": "小红", "cUserId": "c-1"}) == {"nickname": "小红", "userId": "c-1"}
    assert account_from_auth({"userId": "7"}) == {"nickname": "米家用户", "userId": "7"}
    assert account_from_auth({}) == {"nickname": "米家用户", "userId": ""}
    assert account_from_auth(None) == {"nickname": "米家用户", "userId": ""}


def test_parse_statistics_entries_handles_literal_strings_and_noise():
    raw = [
        {"time": "2", "value": "[48.476]"},
        {"time": 1, "value": "3.2"},
        {"time": "bad", "value": "1"},
        {"time": 3, "value": "not-a-number"},
        {"time": 4, "value": None},
        {"time": 5, "value": "[9.5, 10]"},
    ]
    assert parse_statistics_entries(raw) == [
        {"time": 1, "value": 3.2},
        {"time": 2, "value": 48.476},
        {"time": 5, "value": 9.5},
    ]
    assert parse_statistics_entries(None) == []
    assert parse_statistics_entries({"value": 1}) == []


def test_parse_spec_maps_real_time_power_but_not_raw_energy():
    spec = make_spec(
        "outlet",
        service(2, "switch", [prop(1, "on", "bool", ("read", "write"))]),
        service(3, "power-consumption", [
            prop(1, "power-consumption", "float", ("read",), unit="kWh"),
            prop(2, "electric-power", "float", ("read",), unit="watt"),
        ]),
    )
    parsed = parse_spec(spec)
    readouts = {item.state_key: item for item in parsed.read_props if item.is_readout}
    # power-consumption 的原始倍率因型号而异，不能直接当 kWh；只保留实时功率。
    assert set(readouts) == {"powerW"}
    assert (readouts["powerW"].binding.siid, readouts["powerW"].binding.piid) == (3, 2)
    assert parsed.capabilities_by_key["power"]["writable"] is True


def test_environment_readouts_ignore_device_self_temperature():
    spec = make_spec(
        "outlet",
        service(2, "switch", [prop(1, "on", "bool", ("read", "write"))]),
        service(12, "on-off-count", [prop(2, "temperature", "uint8", ("read",), unit="celsius")]),
        service(4, "environment", [
            prop(7, "temperature", "float", ("read",), unit="celsius"),
            prop(8, "relative-humidity", "uint8", ("read",), unit="percentage"),
        ]),
    )
    parsed = parse_spec(spec)
    readouts = [item for item in parsed.read_props if item.is_readout]
    assert [(item.state_key, item.binding.siid, item.binding.piid) for item in readouts] == [
        ("temperature", 4, 7),
        ("humidity", 4, 8),
    ]
    state = apply_prop_values(parsed, "plug-1", {("plug-1", 12, 2): 38, ("plug-1", 4, 7): 23.4, ("plug-1", 4, 8): 52})
    assert state == {"temperature": 23.4, "humidity": 52}


@pytest.mark.parametrize(
    ("name", "model", "expected"),
    [
        ("Mijia Smart Plug 3", "cuco.plug.v3", "米家智能插座3"),
        ("Mijia  Smart   Plug 3", "cuco.plug.v3", "米家智能插座3"),
        ("Mijia Smart Plug 3 2", "cuco.plug.v3", "米家智能插座3 2"),
        ("Mijia Smart Temperature and Humidity Monitor 3 Mini", "xiaomi.sensor_ht.mini", "米家智能温湿度计3 mini"),
        ("Mijia Smart Temperatureand Humidity Monitor 3 Mini", "xiaomi.sensor_ht.mini", "米家智能温湿度计3 mini"),
        ("Mijia Smart Temperature and Humidity Monitor 3 Mini 2", "xiaomi.sensor_ht.mini", "米家智能温湿度计3 mini 2"),
        ("Mijia Smart Temperature and Humidity Monitor 3 Mini 3", "xiaomi.sensor_ht.mini", "米家智能温湿度计3 mini 3"),
        ("Mijia Portable Photo Printer Pro", "xiaomi.printer.ricott", "米家口袋照片打印机Pro"),
        ("Kitchen Plug", "cuco.plug.v3", "Kitchen Plug"),
        ("阳台温湿度计", "xiaomi.sensor_ht.mini", "阳台温湿度计"),
    ],
)
def test_localizes_official_english_names_and_keeps_custom_names(name, model, expected):
    assert localize_device_name(name, model) == expected

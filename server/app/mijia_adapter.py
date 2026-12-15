"""真实米家数据 -> 契约模型的纯函数适配层（不做网络请求，便于单测）。"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

from .capabilities import (
    CAPABILITY_LABELS,
    CAPABILITY_UNITS,
    DEFAULT_RANGES,
    ENUM_ONLY_KEYS,
)

# ---------------------------------------------------------------------------
# MIoT 属性 / 设备类型映射
# ---------------------------------------------------------------------------

CAPABILITY_TYPE_MAP: dict[str, str] = {
    "on": "power",
    "brightness": "brightness",
    "color-temperature": "colorTemp",
    "target-temperature": "targetTemp",
    "mode": "mode",
    "fan-level": "fanSpeed",
    "fan-speed": "fanSpeed",
    "target-position": "position",
    "target-humidity": "humidity",
    "volume": "volume",
    "speed": "speed",
}

READOUT_TYPE_MAP: dict[str, str] = {
    "temperature": "temperature",
    "relative-humidity": "humidity",
    "humidity": "humidity",
    "pm2.5-density": "pm25",
    "pm25-density": "pm25",
    "battery-level": "battery",
    "electric-power": "powerW",
    # 不直接把 power-consumption / electric-energy 原值映射成 kWh：
    # 不同型号的原始倍率差异很大（例如 cuco.plug.v3 是 0.01 kWh/格），
    # 只有经过核对的型号才能通过 get_statistics 换算后展示用电量。
}

# 温湿度 / PM2.5 读数只接受环境类服务。有些插座会在 on-off-count 服务里
# 暴露一个名为 temperature 的设备自检温度，不能当作室内温度展示。
ENVIRONMENT_SERVICE_HINTS: tuple[str, ...] = (
    "environment", "temperature", "humidity", "sensor", "air-quality", "airquality",
)
ENVIRONMENT_READOUT_KEYS: frozenset[str] = frozenset({"temperature", "humidity", "pm25"})

MIOT_UNIT_LABELS: dict[str, str] = {
    "percentage": "%",
    "kelvin": "K",
    "celsius": "℃",
}

# device:<type> 段 -> DeviceCategory
SPEC_DEVICE_CATEGORY_MAP: dict[str, str] = {
    "light": "light",
    "air-conditioner": "air-conditioner",
    "air-purifier": "purifier",
    "humidifier": "humidifier",
    "fan": "fan",
    "curtain": "curtain",
    "switch": "switch",
    "outlet": "outlet",
    "plug": "outlet",
    "socket": "outlet",
    "sensor": "sensor",
    "temperature-humidity-sensor": "sensor",
    "vacuum": "vacuum",
    "robot-vacuum": "vacuum",
    "sweeper": "vacuum",
    "speaker": "speaker",
    "smart-speaker": "speaker",
    "heater": "heater",
    "pet-feeder": "pet-feeder",
    "gateway": "gateway",
    "lock": "lock",
    "camera": "camera",
}

# model 关键词（小写子串匹配）；按从具体到宽泛的顺序检查
MODEL_CATEGORY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("air-conditioner", ("aircondition", "air-condition", "air_condition", "air conditioner")),
    ("purifier", ("purifier", "airpurifier", "air-purifier")),
    ("humidifier", ("humidifier",)),
    ("heater", ("heater", "heating", "thermostat", "water-heater")),
    ("pet-feeder", ("pet-feeder", "petfeeder", "pet_feeder", "pet_waterer", "pet-waterer", "pet_food", "feeder")),
    ("vacuum", ("vacuum", "roborock", "sweeper", "robot-vacuum")),
    ("camera", ("camera", "ipc")),
    ("lock", ("doorlock", "door-lock", "smartlock", "lock")),
    ("gateway", ("gateway", "zigbee", "central-hub", "central_hub", "mesh")),
    ("speaker", ("speaker", "xiaoai", "xiaoi", "soundbar")),
    ("curtain", ("curtain", "window-opener", "window_opener", "ctmt")),
    ("outlet", ("plug", "outlet", "socket", "powerstrip", "power-strip")),
    ("switch", ("switch",)),
    ("sensor", ("sensor", "thermo", "hygrometer")),
    ("fan", ("fan", "circulator")),
    ("light", ("light", "lamp", "bulb", "ceiling", "screenbar", "downlight")),
]

SCENE_KIND_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("morning", ("晨", "早", "起床", "morning", "wake", "sunrise")),
    ("away", ("离家", "外出", "上班", "无人", "away", "leave")),
    ("movie", ("观影", "电影", "影院", "movie", "cinema", "theater", "film")),
    ("focus", ("专注", "工作", "学习", "看书", "focus", "work", "study")),
    ("sleep", ("晚安", "睡眠", "睡觉", "睡前", "sleep", "night")),
    ("home", ("回家", "到家", "home")),
    ("garden", ("庭院", "花园", "院子", "garden", "yard", "patio")),
]

# 这些服务里的同名属性（例如指示灯 on）不代表设备的主能力，解析时跳过。
SKIP_SERVICE_SUFFIXES = {"device-information", "indicator-light"}


def _type_suffix(type_urn: Any) -> str:
    """取 URN 中第 4 段（type 名字），例如 urn:miot-spec-v2:property:on:... -> on。"""
    text = str(type_urn or "")
    parts = text.split(":")
    if len(parts) >= 4:
        return parts[3].strip().lower()
    return text.strip().lower()


def device_type_from_spec_type(spec_type: Any) -> str | None:
    """urn:miot-spec-v2:device:light:... -> light；不合法返回 None。"""
    if not spec_type:
        return None
    parts = str(spec_type).split(":")
    if len(parts) >= 4 and parts[2].strip().lower() == "device":
        value = parts[3].strip().lower()
        return value or None
    return None


def _category_from_keywords(text: str) -> str | None:
    lowered = str(text or "").lower()
    for category, keywords in MODEL_CATEGORY_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return category
    return None


def category_from_spec_type(spec_type: Any) -> str | None:
    device_type = device_type_from_spec_type(spec_type)
    if not device_type:
        return None
    mapped = SPEC_DEVICE_CATEGORY_MAP.get(device_type)
    if mapped:
        return mapped
    return _category_from_keywords(device_type)


def category_for_device(spec_type: Any, model: Any) -> str:
    """优先用 spec_type 的 device:<type> 段，其次 model 关键词，默认 other。"""
    category = category_from_spec_type(spec_type)
    if category:
        return category
    return _category_from_keywords(str(model or "")) or "other"


def scene_kind_for_name(name: Any) -> str:
    """按名称关键词映射契约建议的 scene.kind 令牌，否则 automation。"""
    text = str(name or "").lower()
    for kind, keywords in SCENE_KIND_KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return kind
    return "automation"


# ---------------------------------------------------------------------------
# 规格解析
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PropBinding:
    """一个 MIoT 属性（siid/piid）以及回写时需要的信息。"""

    siid: int
    piid: int
    fmt: str = "unknown"          # bool / int / float / string / unknown
    enum_raw: dict[str, Any] | None = None   # option token -> 原始枚举值


@dataclass(frozen=True)
class ReadProp:
    """需要读取的属性：state_key 为能力键或读数键。"""

    state_key: str
    binding: PropBinding
    is_readout: bool = False


@dataclass
class ParsedSpec:
    capabilities: list[dict[str, Any]] = field(default_factory=list)
    capabilities_by_key: dict[str, dict[str, Any]] = field(default_factory=dict)
    control_props: dict[str, PropBinding] = field(default_factory=dict)
    read_props: list[ReadProp] = field(default_factory=list)


def empty_parsed_spec() -> ParsedSpec:
    return ParsedSpec()


def _to_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_number(value: Any) -> int | float:
    """把接口返回值转成数值（bool 不算数值）；失败抛 ValueError。"""
    if isinstance(value, bool):
        raise ValueError("bool is not a number")
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("non-finite number")
        return value
    if isinstance(value, str):
        text = value.strip()
        try:
            return int(text)
        except ValueError:
            number = float(text)
            if not math.isfinite(number):
                raise ValueError("non-finite number") from None
            return number
    raise ValueError("not a number")


def _normalise_format(fmt: Any) -> str:
    text = str(fmt or "").strip().lower()
    if text.startswith("bool"):
        return "bool"
    if text.startswith("uint") or text.startswith("int"):
        return "int"
    if text.startswith("float") or text.startswith("double"):
        return "float"
    if text.startswith("string"):
        return "string"
    return text or "unknown"


def _access_set(raw: Any) -> set[str]:
    if isinstance(raw, str):
        return {raw.strip().lower()}
    if isinstance(raw, (list, tuple, set)):
        return {str(item).strip().lower() for item in raw if isinstance(item, (str, int))}
    return set()


def _raw_token(value: Any) -> str:
    """枚举原值 -> 稳定字符串令牌（2 / 2.0 都 -> "2"）。"""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return str(int(value))
    return str(value)


def enum_token(raw_value: Any, enum_raw: dict[str, Any] | None) -> str:
    """接口返回的原始枚举值 -> option.value 字符串令牌（尽量匹配到已定义的 option）。"""
    if enum_raw:
        if isinstance(raw_value, str):
            if raw_value in enum_raw:
                return raw_value
            stripped = raw_value.strip()
            if stripped in enum_raw:
                return stripped
        token = _raw_token(raw_value)
        if token in enum_raw:
            return token
        if isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool):
            for option_value, original in enum_raw.items():
                if isinstance(original, (int, float)) and not isinstance(original, bool) and float(original) == float(raw_value):
                    return option_value
        return token
    return _raw_token(raw_value)


def _unit_for(prop_unit: Any, capability_key: str) -> str | None:
    if isinstance(prop_unit, str):
        mapped = MIOT_UNIT_LABELS.get(prop_unit.strip().lower())
        if mapped:
            return mapped
    return CAPABILITY_UNITS.get(capability_key)


def _build_capability(
    capability_key: str,
    prop: dict[str, Any],
    siid: int,
    piid: int,
    readable: bool,
    writable: bool,
) -> tuple[dict[str, Any], PropBinding] | None:
    if not readable and not writable:
        return None
    fmt = _normalise_format(prop.get("format"))
    value_list = prop.get("value-list")
    value_range = prop.get("value-range")
    enum_raw: dict[str, Any] | None = None
    capability: dict[str, Any] = {
        "key": capability_key,
        "label": CAPABILITY_LABELS.get(capability_key, capability_key),
        "writable": bool(writable),
    }

    if capability_key == "power":
        # 契约要求 power 为 boolean。极少数设备用 0/1 表示，写入时按 format 还原。
        capability["type"] = "boolean"
    elif capability_key in ENUM_ONLY_KEYS or (isinstance(value_list, list) and len(value_list) > 0):
        if not isinstance(value_list, list) or not value_list:
            return None  # mode/fanSpeed/speed 必须是 enum，没有 value-list 时宁可不暴露
        options: list[dict[str, str]] = []
        enum_raw = {}
        for item in value_list:
            if not isinstance(item, dict) or "value" not in item:
                continue
            raw = item.get("value")
            token = _raw_token(raw)
            if token in enum_raw:
                continue
            label = item.get("comment") or item.get("description") or token
            enum_raw[token] = raw
            options.append({"value": token, "label": str(label)})
        if not options:
            return None
        capability["type"] = "enum"
        capability["options"] = options
    elif fmt == "bool":
        capability["type"] = "boolean"
    else:
        numbers: tuple[int | float, int | float, int | float] | None = None
        if isinstance(value_range, (list, tuple)) and len(value_range) >= 2:
            try:
                low = _to_number(value_range[0])
                high = _to_number(value_range[1])
                step: int | float = _to_number(value_range[2]) if len(value_range) >= 3 else 1
            except (ValueError, TypeError, IndexError):
                numbers = None
            else:
                if step <= 0:
                    step = DEFAULT_RANGES.get(capability_key, {}).get("step", 1)
                numbers = (low, high, step)
        if numbers is None:
            default = DEFAULT_RANGES.get(capability_key)
            if default is None:
                return None
            numbers = (default["min"], default["max"], default["step"])
        low, high, step = numbers
        if float(low) >= float(high):
            return None
        capability["type"] = "range"
        rng: dict[str, Any] = {"min": low, "max": high, "step": step}
        unit = _unit_for(prop.get("unit"), capability_key)
        if unit:
            rng["unit"] = unit
        capability["range"] = rng

    binding = PropBinding(siid=siid, piid=piid, fmt=fmt, enum_raw=enum_raw)
    return capability, binding


def parse_spec(spec: Any) -> ParsedSpec:
    """解析 miot-spec-v2 instance 的原始 JSON（services[].properties[]）。

    - 能力属性按 type 后缀映射到 CapabilityKey；只读属性也保留为 capability(writable=false)。
    - 主服务（service 类型与设备类型同名）优先，其次其它服务；跳过 device-information / indicator-light。
    - 同一能力键只取第一个匹配；同一 state 键的读数优先级低于能力。
    非法的 spec 结构抛 ValueError，由调用方降级处理。
    """
    if not isinstance(spec, dict):
        raise ValueError("spec 必须是 JSON 对象")
    services = spec.get("services")
    if not isinstance(services, list):
        raise ValueError("spec 缺少 services 列表")
    device_type = device_type_from_spec_type(spec.get("type") or spec.get("spec_type") or "")

    primary: list[dict[str, Any]] = []
    others: list[dict[str, Any]] = []
    for service in services:
        if not isinstance(service, dict):
            continue
        suffix = _type_suffix(service.get("type"))
        if suffix in SKIP_SERVICE_SUFFIXES:
            continue
        if device_type and suffix == device_type:
            primary.append(service)
        else:
            others.append(service)

    parsed = ParsedSpec()
    capability_reads: list[ReadProp] = []
    readout_reads: list[ReadProp] = []

    for service in primary + others:
        siid = _to_int(service.get("iid"))
        if siid is None:
            continue
        service_suffix = _type_suffix(service.get("type")).lower()
        properties = service.get("properties")
        if not isinstance(properties, list):
            continue
        for prop in properties:
            if not isinstance(prop, dict):
                continue
            piid = _to_int(prop.get("iid"))
            if piid is None:
                continue
            suffix = _type_suffix(prop.get("type"))
            access = _access_set(prop.get("access"))
            readable = "read" in access
            writable = "write" in access
            capability_key = CAPABILITY_TYPE_MAP.get(suffix)
            if capability_key is not None:
                if capability_key in parsed.capabilities_by_key:
                    continue
                built = _build_capability(capability_key, prop, siid, piid, readable, writable)
                if built is None:
                    continue
                capability, binding = built
                parsed.capabilities.append(capability)
                parsed.capabilities_by_key[capability_key] = capability
                if writable:
                    parsed.control_props[capability_key] = binding
                if readable:
                    capability_reads.append(ReadProp(capability_key, binding, False))
                continue
            readout_key = READOUT_TYPE_MAP.get(suffix)
            if readout_key is not None and readable:
                if readout_key in ENVIRONMENT_READOUT_KEYS and not any(
                    hint in service_suffix for hint in ENVIRONMENT_SERVICE_HINTS
                ):
                    continue
                binding = PropBinding(siid=siid, piid=piid, fmt=_normalise_format(prop.get("format")))
                readout_reads.append(ReadProp(readout_key, binding, True))

    parsed.read_props = capability_reads + readout_reads
    return parsed


def coerce_state_value(capability: dict[str, Any], binding: PropBinding | None, raw_value: Any) -> Any:
    """把 MIoT 返回的原始属性值转成契约 state 值：bool / number / option token 字符串。"""
    cap_type = capability.get("type")
    if cap_type == "boolean":
        if isinstance(raw_value, str):
            return raw_value.strip().lower() in {"1", "true", "on", "yes"}
        return bool(raw_value)
    if cap_type == "enum":
        return enum_token(raw_value, binding.enum_raw if binding else None)
    return _to_number(raw_value)


def apply_prop_values(parsed: ParsedSpec, did: str, values: dict[tuple[str, int, int], Any]) -> dict[str, Any]:
    """按 (did, siid, piid) 的批量读取结果回填一台设备的 state。

    - 能力属性的值优先；读数键若与该设备某个能力键同名（如加湿器的 humidity），不覆盖。
    - 缺失 / 无法转换的单个字段直接跳过，不影响其它字段。
    """
    state: dict[str, Any] = {}
    for read_prop in parsed.read_props:
        key = (did, read_prop.binding.siid, read_prop.binding.piid)
        if key not in values:
            continue
        raw = values[key]
        if raw is None:
            continue
        if read_prop.state_key in state:
            continue
        if read_prop.is_readout:
            if read_prop.state_key in parsed.capabilities_by_key:
                continue
            try:
                state[read_prop.state_key] = _to_number(raw)
            except (ValueError, TypeError):
                continue
            continue
        capability = parsed.capabilities_by_key.get(read_prop.state_key)
        if capability is None:
            continue
        try:
            state[read_prop.state_key] = coerce_state_value(capability, read_prop.binding, raw)
        except (ValueError, TypeError, KeyError):
            continue
    return state


def _parse_stat_number(value: Any) -> float | None:
    """米家统计接口的 value 可能是数字、数字字符串，或形如 "[48.476]" 的数组字符串。

    只做安全的字面量解析，绝不调用 eval；无法解析时返回 None。
    """
    import ast

    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            parsed: Any = ast.literal_eval(text)
        except (ValueError, SyntaxError):
            try:
                parsed = float(text)
            except ValueError:
                return None
        if isinstance(parsed, (list, tuple)) and parsed:
            parsed = parsed[0]
        if isinstance(parsed, bool) or not isinstance(parsed, (int, float)):
            return None
        number = float(parsed)
        return number if math.isfinite(number) else None
    return None


def parse_statistics_entries(raw: Any) -> list[dict[str, Any]]:
    """把 mijiaAPI.get_statistics() 的返回值规范为按时间升序的 [{time, value}]。

    统计接口仅支持部分设备，且不同型号的 key / data_type 不同；任何异常结构都按空结果处理，
    由服务层降级为“暂无历史数据”。
    """
    if not isinstance(raw, list):
        return []
    by_time: dict[int, float] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        timestamp = _to_int(item.get("time"))
        number = _parse_stat_number(item.get("value"))
        if timestamp is None or timestamp <= 0 or number is None:
            continue
        by_time[timestamp] = number
    return [{"time": timestamp, "value": by_time[timestamp]} for timestamp in sorted(by_time)]


def raw_value_for_write(capability: dict[str, Any], binding: PropBinding, value: Any) -> Any:
    """把已校验的用户值转成 set_devices_prop 需要的原始类型。"""
    cap_type = capability.get("type")
    if cap_type == "boolean":
        flag = bool(value)
        if binding.fmt == "int":
            return 1 if flag else 0
        if binding.fmt == "float":
            return 1.0 if flag else 0.0
        return flag
    if cap_type == "enum":
        if binding.enum_raw and str(value) in binding.enum_raw:
            return binding.enum_raw[str(value)]
        return value
    if cap_type == "range":
        if binding.fmt == "int":
            return int(round(float(value)))
        if binding.fmt == "float":
            return float(value)
        if binding.fmt == "bool":
            return bool(value)
        return value
    return value


# ---------------------------------------------------------------------------
# 组织真实快照的纯函数
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# 真实设备名称中文化
# ---------------------------------------------------------------------------

# 仅翻译「米家官方英文产品名」，用户自定义名称（即使含英文）保持原样。
# 同一型号有多台时，保留原名称末尾的编号，避免三只温湿度计重名。
DEVICE_NAME_ZH_BY_MODEL: dict[str, tuple[re.Pattern[str], str]] = {
    "cuco.plug.v3": (
        re.compile(r"^Mijia\s+Smart\s+Plug\s+3(?:\s+(\d+))?$", re.IGNORECASE),
        "米家智能插座3",
    ),
    "xiaomi.sensor_ht.mini": (
        re.compile(r"^Mijia\s+Smart\s+Temperature\s*(?:and\s*)?Humidity\s+Monitor\s+3\s+Mini(?:\s+(\d+))?$", re.IGNORECASE),
        "米家智能温湿度计3 mini",
    ),
    "xiaomi.printer.ricott": (
        re.compile(r"^Mijia\s+Portable\s+Photo\s+Printer\s+Pro(?:\s+(\d+))?$", re.IGNORECASE),
        "米家口袋照片打印机Pro",
    ),
}


def localize_device_name(name: Any, model: Any) -> str:
    """把已知型号的官方英文产品名转为中文；其它名称只做空白归一化并保留。"""
    text = " ".join(str(name or "").split())
    if not text:
        return ""
    rule = DEVICE_NAME_ZH_BY_MODEL.get(str(model or "").lower())
    if rule is not None:
        pattern, zh_name = rule
        match = pattern.fullmatch(text)
        if match:
            suffix = match.group(1)
            return f"{zh_name} {suffix}" if suffix else zh_name
    return text

def build_room_index(homes_raw: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """did -> 所属家庭/房间（由 home.roomlist[].dids 反查）。"""
    index: dict[str, dict[str, str]] = {}
    for home in homes_raw:
        if not isinstance(home, dict):
            continue
        home_id = str(home.get("id", ""))
        home_name = str(home.get("name") or "未命名家庭")
        for room in home.get("roomlist") or []:
            if not isinstance(room, dict):
                continue
            room_id = str(room.get("id", ""))
            room_name = str(room.get("name") or "未命名房间")
            for did in room.get("dids") or []:
                if isinstance(did, (str, int)):
                    index[str(did)] = {
                        "homeId": home_id,
                        "homeName": home_name,
                        "roomId": room_id,
                        "roomName": room_name,
                    }
    return index


def build_homes(homes_raw: list[dict[str, Any]], devices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按接口给的家庭/房间生成 Home（数量由规范化后的设备统计，不伪造设备）。"""
    by_home: dict[str, list[dict[str, Any]]] = {}
    for device in devices:
        by_home.setdefault(str(device.get("homeId", "")), []).append(device)
    homes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for home in homes_raw:
        if not isinstance(home, dict):
            continue
        home_id = str(home.get("id", ""))
        if home_id in seen:
            continue
        seen.add(home_id)
        home_devices = by_home.get(home_id, [])
        rooms: list[dict[str, Any]] = []
        for room in home.get("roomlist") or []:
            if not isinstance(room, dict):
                continue
            room_id = str(room.get("id", ""))
            rooms.append({
                "id": room_id,
                "name": str(room.get("name") or "未命名房间"),
                "deviceCount": sum(1 for device in home_devices if str(device.get("roomId", "")) == room_id),
            })
        homes.append({
            "id": home_id,
            "name": str(home.get("name") or "未命名家庭"),
            "roomCount": len(rooms),
            "deviceCount": len(home_devices),
            "onlineCount": sum(1 for device in home_devices if device.get("online")),
            "rooms": rooms,
        })
    return homes


def build_scenes(scenes_raw: list[dict[str, Any]], homes_raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """把 get_scenes_list() 的原始场景标准化；homeName 从 homes 对齐，kind 按名称关键词。"""
    home_names = {
        str(home.get("id", "")): str(home.get("name") or "未命名家庭")
        for home in homes_raw if isinstance(home, dict)
    }
    scenes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for scene in scenes_raw:
        if not isinstance(scene, dict):
            continue
        scene_id = scene.get("scene_id", scene.get("id"))
        if scene_id is None:
            continue
        scene_id = str(scene_id)
        if scene_id in seen:
            continue
        seen.add(scene_id)
        name = str(scene.get("name") or "未命名场景")
        home_id = str(scene.get("home_id") or "")
        scenes.append({
            "id": scene_id,
            "name": name,
            "homeId": home_id,
            "homeName": home_names.get(home_id, "未知家庭"),
            "kind": scene_kind_for_name(name),
        })
    return scenes


REAL_ENERGY_INSIGHT = "接入更多米家电器后，这里会显示能耗趋势。"


def build_real_energy() -> dict[str, Any]:
    """真实模式没有能耗接口：按契约返回不可用的空结构。"""
    return {
        "available": False,
        "totalKwh": 0,
        "previousKwh": None,
        "unit": "kWh",
        "daily": [],
        "breakdown": [],
        "insight": REAL_ENERGY_INSIGHT,
    }


def account_from_auth(auth_data: Any) -> dict[str, str]:
    """从 auth_data 尽力取账号显示信息；拿不到昵称时用中性占位，不伪造真实姓名。"""
    data = auth_data if isinstance(auth_data, dict) else {}
    user_id = data.get("userId") or data.get("cUserId") or ""
    nickname = data.get("nickname") or data.get("userName") or data.get("miliaoNick") or data.get("name")
    return {
        "nickname": str(nickname) if nickname else "米家用户",
        "userId": str(user_id),
    }

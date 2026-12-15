"""演示模式的数据与内存状态机。

两处家庭 / 10 个房间 / 20 台设备（17 + 3）/ 7 个场景 / 一周能耗，以及用电与温湿度历史。
所有控制与场景只改内存，不联网、不写盘；重新进入演示模式会恢复初始状态。
"""
from __future__ import annotations

import math
from copy import deepcopy
from datetime import date, datetime, timedelta
from threading import RLock
from typing import Any

from .capabilities import CAPABILITY_UNITS, describe_value_change, validate_capability_value
from .errors import ApiError, capability_unsupported, device_not_found, device_offline, scene_not_found
from .timeutil import utc_now_iso

DEMO_ACCOUNT: dict[str, str] = {"nickname": "林逸", "userId": "demo"}

# ---------------------------------------------------------------------------
# 能力构造辅助
# ---------------------------------------------------------------------------


def _power() -> dict[str, Any]:
    return {"key": "power", "type": "boolean", "label": "开关", "writable": True}


def _range(key: str, label: str, low: int | float, high: int | float, step: int | float) -> dict[str, Any]:
    rng: dict[str, Any] = {"min": low, "max": high, "step": step}
    unit = CAPABILITY_UNITS.get(key)
    if unit:
        rng["unit"] = unit
    return {"key": key, "type": "range", "label": label, "writable": True, "range": rng}


def _enum(key: str, label: str, options: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "key": key,
        "type": "enum",
        "label": label,
        "writable": True,
        "options": [{"value": value, "label": text} for value, text in options],
    }


def _brightness() -> dict[str, Any]:
    return _range("brightness", "亮度", 0, 100, 1)


def _color_temp() -> dict[str, Any]:
    return _range("colorTemp", "色温", 2700, 6500, 100)


def _light_capabilities(*, color_temp: bool = True) -> list[dict[str, Any]]:
    caps = [_power(), _brightness()]
    if color_temp:
        caps.append(_color_temp())
    return caps


AC_MODES = [("cool", "制冷"), ("heat", "制热"), ("dry", "除湿"), ("fan", "送风"), ("auto", "自动")]
AC_FAN_SPEEDS = [("auto", "自动"), ("low", "低风"), ("medium", "中风"), ("high", "高风")]
PURIFIER_MODES = [("auto", "自动"), ("sleep", "睡眠"), ("favorite", "最爱")]
PURIFIER_FAN_SPEEDS = [("auto", "自动"), ("low", "低风"), ("medium", "中风"), ("high", "高风")]
HUMIDIFIER_MODES = [("auto", "自动"), ("sleep", "睡眠"), ("strong", "强劲")]


def _air_conditioner_capabilities() -> list[dict[str, Any]]:
    return [
        _power(),
        _range("targetTemp", "目标温度", 16, 30, 0.5),
        _enum("mode", "模式", AC_MODES),
        _enum("fanSpeed", "风速", AC_FAN_SPEEDS),
    ]


# ---------------------------------------------------------------------------
# 家庭 / 房间
# ---------------------------------------------------------------------------

DEMO_HOMES: list[dict[str, Any]] = [
    {
        "id": "home-yunqi",
        "name": "云栖公寓",
        "rooms": [
            {"id": "room-yunqi-living", "name": "客厅"},
            {"id": "room-yunqi-master", "name": "主卧"},
            {"id": "room-yunqi-study", "name": "书房"},
            {"id": "room-yunqi-second", "name": "次卧"},
            {"id": "room-yunqi-kitchen", "name": "厨房"},
            {"id": "room-yunqi-balcony", "name": "阳台"},
            {"id": "room-yunqi-entry", "name": "玄关"},
        ],
    },
    {
        "id": "home-hupan",
        "name": "湖畔小院",
        "rooms": [
            {"id": "room-hupan-yard", "name": "庭院"},
            {"id": "room-hupan-living", "name": "客厅"},
            {"id": "room-hupan-porch", "name": "门廊"},
        ],
    },
]

HOME_BY_ID = {item["id"]: item for item in DEMO_HOMES}
ROOM_BY_ID = {room["id"]: room for home in DEMO_HOMES for room in home["rooms"]}

# ---------------------------------------------------------------------------
# 设备（种子数据；state 仅包含能力键与 temperature/humidity/pm25/battery/powerW 读数）
# ---------------------------------------------------------------------------

DEMO_DEVICES: list[dict[str, Any]] = [
    # ---- 云栖公寓 · 客厅 ----
    {
        "id": "yunqi-living-ceiling", "name": "客厅吊灯", "model": "yeelink.light.ceilingpro",
        "category": "light", "home_id": "home-yunqi", "room_id": "room-yunqi-living", "online": True,
        "capabilities": _light_capabilities(),
        "state": {"power": True, "brightness": 68, "colorTemp": 3800, "temperature": 24.6, "humidity": 52, "pm25": 12},
    },
    {
        "id": "yunqi-reading-lamp", "name": "落地阅读灯", "model": "yeelink.light.stand",
        "category": "light", "home_id": "home-yunqi", "room_id": "room-yunqi-living", "online": True,
        "capabilities": _light_capabilities(),
        "state": {"power": False, "brightness": 45, "colorTemp": 3400},
    },
    {
        "id": "yunqi-living-ac", "name": "客厅空调", "model": "xiaomi.aircondition.mc5",
        "category": "air-conditioner", "home_id": "home-yunqi", "room_id": "room-yunqi-living", "online": True,
        "capabilities": _air_conditioner_capabilities(),
        "state": {"power": True, "targetTemp": 24, "mode": "cool", "fanSpeed": "auto"},
    },
    {
        "id": "yunqi-sheer-curtain", "name": "南向纱帘", "model": "mijia.curtain.ctmt1",
        "category": "curtain", "home_id": "home-yunqi", "room_id": "room-yunqi-living", "online": True,
        "capabilities": [_range("position", "开合度", 0, 100, 1)],
        "state": {"position": 72},
    },
    {
        "id": "yunqi-purifier", "name": "空气净化器", "model": "xiaomi.airpurifier.4",
        "category": "purifier", "home_id": "home-yunqi", "room_id": "room-yunqi-living", "online": True,
        "capabilities": [_power(), _enum("mode", "模式", PURIFIER_MODES), _enum("fanSpeed", "风速", PURIFIER_FAN_SPEEDS)],
        "state": {"power": True, "mode": "auto", "fanSpeed": "low", "pm25": 12},
    },
    {
        "id": "yunqi-xiaoai-speaker", "name": "小爱音箱", "model": "xiaomi.wifispeaker.lx06",
        "category": "speaker", "home_id": "home-yunqi", "room_id": "room-yunqi-living", "online": True,
        "capabilities": [_range("volume", "音量", 0, 100, 1)],
        "state": {"volume": 35},
    },
    {
        "id": "yunqi-vacuum", "name": "扫拖机器人", "model": "roborock.vacuum.a60",
        "category": "vacuum", "home_id": "home-yunqi", "room_id": "room-yunqi-living", "online": True,
        "capabilities": [],
        "state": {"battery": 78, "powerW": 0},
    },
    # ---- 云栖公寓 · 主卧 ----
    {
        "id": "yunqi-master-bedside", "name": "主卧床头灯", "model": "yeelink.light.ml2",
        "category": "light", "home_id": "home-yunqi", "room_id": "room-yunqi-master", "online": True,
        "capabilities": _light_capabilities(),
        "state": {"power": False, "brightness": 35, "colorTemp": 3000},
    },
    {
        "id": "yunqi-master-ac", "name": "主卧空调", "model": "xiaomi.aircondition.mc5",
        "category": "air-conditioner", "home_id": "home-yunqi", "room_id": "room-yunqi-master", "online": True,
        "capabilities": _air_conditioner_capabilities(),
        "state": {"power": False, "targetTemp": 26, "mode": "auto", "fanSpeed": "auto"},
    },
    {
        "id": "yunqi-humidifier", "name": "无雾加湿器", "model": "xiaomi.humidifier.3",
        "category": "humidifier", "home_id": "home-yunqi", "room_id": "room-yunqi-master", "online": True,
        "capabilities": [_power(), _range("humidity", "湿度", 30, 80, 5), _enum("mode", "模式", HUMIDIFIER_MODES)],
        "state": {"power": True, "humidity": 55, "mode": "auto"},
    },
    # ---- 云栖公寓 · 书房 ----
    {
        "id": "yunqi-study-monitor", "name": "书房屏幕挂灯", "model": "yeelink.light.screenbar",
        "category": "light", "home_id": "home-yunqi", "room_id": "room-yunqi-study", "online": True,
        "capabilities": _light_capabilities(),
        "state": {"power": True, "brightness": 60, "colorTemp": 4200},
    },
    {
        "id": "yunqi-study-plug", "name": "书房智能插座", "model": "cuco.plug.cp5pro",
        "category": "outlet", "home_id": "home-yunqi", "room_id": "room-yunqi-study", "online": True,
        "capabilities": [_power()],
        "state": {"power": True, "powerW": 86.5, "energyKwh": 128.6},
    },
    # ---- 云栖公寓 · 次卧（离线） ----
    {
        "id": "yunqi-second-ceiling", "name": "次卧吸顶灯", "model": "yeelink.light.ceiling22",
        "category": "light", "home_id": "home-yunqi", "room_id": "room-yunqi-second", "online": False,
        "capabilities": _light_capabilities(),
        "state": {"power": False, "brightness": 50, "colorTemp": 4000},
    },
    # ---- 云栖公寓 · 厨房 ----
    {
        "id": "yunqi-kitchen-sensor", "name": "厨房温湿度计", "model": "miaomiaoce.sensor_ht.t2",
        "category": "sensor", "home_id": "home-yunqi", "room_id": "room-yunqi-kitchen", "online": True,
        "capabilities": [],
        "state": {"temperature": 26.1, "humidity": 58, "battery": 18},
    },
    # ---- 云栖公寓 · 阳台 ----
    {
        "id": "yunqi-balcony-curtain", "name": "阳台遮光帘", "model": "mijia.curtain.ctmt1",
        "category": "curtain", "home_id": "home-yunqi", "room_id": "room-yunqi-balcony", "online": True,
        "capabilities": [_range("position", "开合度", 0, 100, 1)],
        "state": {"position": 100},
    },
    # ---- 云栖公寓 · 玄关 ----
    {
        "id": "yunqi-entry-lamp", "name": "玄关感应灯", "model": "yeelink.light.motion",
        "category": "light", "home_id": "home-yunqi", "room_id": "room-yunqi-entry", "online": True,
        "capabilities": [_power(), _brightness()],
        "state": {"power": False, "brightness": 20, "battery": 86},
    },
    {
        "id": "yunqi-entry-switch", "name": "玄关墙壁开关", "model": "lumi.switch.b1nacn02",
        "category": "switch", "home_id": "home-yunqi", "room_id": "room-yunqi-entry", "online": True,
        "capabilities": [_power()],
        "state": {"power": True, "powerW": 24.8, "energyKwh": 42.35},
    },
    # ---- 湖畔小院 ----
    {
        "id": "hupan-garden-light", "name": "庭院灯", "model": "yeelink.light.garden",
        "category": "light", "home_id": "home-hupan", "room_id": "room-hupan-yard", "online": True,
        "capabilities": _light_capabilities(),
        "state": {"power": True, "brightness": 40, "colorTemp": 2700},
    },
    {
        "id": "hupan-living-ac", "name": "客厅空调", "model": "xiaomi.aircondition.mc5",
        "category": "air-conditioner", "home_id": "home-hupan", "room_id": "room-hupan-living", "online": True,
        "capabilities": _air_conditioner_capabilities(),
        "state": {"power": False, "targetTemp": 27, "mode": "auto", "fanSpeed": "auto"},
    },
    {
        "id": "hupan-camera", "name": "安防摄像头", "model": "chuangmi.camera.51a",
        "category": "camera", "home_id": "home-hupan", "room_id": "room-hupan-porch", "online": True,
        "capabilities": [_power()],
        "state": {"power": True, "powerW": 3.2},
    },
]

# ---------------------------------------------------------------------------
# 场景（effects: device_id -> {capability: target_value}）
# ---------------------------------------------------------------------------

DEMO_SCENES: list[dict[str, Any]] = [
    {
        "id": "scene-morning", "name": "晨起模式", "kind": "morning", "home_id": "home-yunqi",
        "effects": {
            "yunqi-master-bedside": {"power": True, "brightness": 55, "colorTemp": 3500},
            "yunqi-sheer-curtain": {"position": 100},
            "yunqi-living-ceiling": {"power": False},
            "yunqi-xiaoai-speaker": {"volume": 30},
        },
    },
    {
        "id": "scene-home", "name": "回家模式", "kind": "home", "home_id": "home-yunqi",
        "effects": {
            "yunqi-entry-lamp": {"power": True, "brightness": 70},
            "yunqi-living-ceiling": {"power": True, "brightness": 80, "colorTemp": 3600},
            "yunqi-living-ac": {"power": True, "targetTemp": 25, "mode": "cool", "fanSpeed": "auto"},
            "yunqi-sheer-curtain": {"position": 80},
            "yunqi-xiaoai-speaker": {"volume": 40},
        },
    },
    {
        "id": "scene-movie", "name": "观影模式", "kind": "movie", "home_id": "home-yunqi",
        "effects": {
            "yunqi-living-ceiling": {"power": True, "brightness": 18, "colorTemp": 3000},
            "yunqi-reading-lamp": {"power": True, "brightness": 25, "colorTemp": 2800},
            "yunqi-sheer-curtain": {"position": 0},
            "yunqi-balcony-curtain": {"position": 0},
            "yunqi-living-ac": {"power": True, "targetTemp": 25, "mode": "cool", "fanSpeed": "low"},
            "yunqi-xiaoai-speaker": {"volume": 55},
            "yunqi-master-bedside": {"power": False},
        },
    },
    {
        "id": "scene-focus", "name": "专注模式", "kind": "focus", "home_id": "home-yunqi",
        "effects": {
            "yunqi-study-monitor": {"power": True, "brightness": 85, "colorTemp": 4800},
            "yunqi-study-plug": {"power": True},
            "yunqi-living-ceiling": {"power": False},
            "yunqi-living-ac": {"power": True, "targetTemp": 26, "mode": "cool", "fanSpeed": "low"},
            "yunqi-sheer-curtain": {"position": 100},
            "yunqi-xiaoai-speaker": {"volume": 25},
        },
    },
    {
        "id": "scene-sleep", "name": "晚安模式", "kind": "sleep", "home_id": "home-yunqi",
        "effects": {
            "yunqi-living-ceiling": {"power": False},
            "yunqi-reading-lamp": {"power": False},
            "yunqi-living-ac": {"power": True, "targetTemp": 26, "mode": "cool", "fanSpeed": "low"},
            "yunqi-master-bedside": {"power": False},
            "yunqi-master-ac": {"power": True, "targetTemp": 25, "mode": "cool", "fanSpeed": "low"},
            "yunqi-sheer-curtain": {"position": 0},
            "yunqi-balcony-curtain": {"position": 0},
            "yunqi-humidifier": {"power": True, "humidity": 60, "mode": "sleep"},
            "yunqi-purifier": {"power": True, "mode": "sleep", "fanSpeed": "low"},
            "yunqi-xiaoai-speaker": {"volume": 15},
            "yunqi-entry-lamp": {"power": False},
        },
    },
    {
        "id": "scene-away", "name": "离家模式", "kind": "away", "home_id": "home-yunqi",
        "effects": {
            "yunqi-living-ceiling": {"power": False},
            "yunqi-reading-lamp": {"power": False},
            "yunqi-living-ac": {"power": False},
            "yunqi-master-bedside": {"power": False},
            "yunqi-master-ac": {"power": False},
            "yunqi-study-monitor": {"power": False},
            "yunqi-study-plug": {"power": False},
            "yunqi-entry-lamp": {"power": False},
            "yunqi-purifier": {"power": False},
            "yunqi-humidifier": {"power": False},
            "yunqi-sheer-curtain": {"position": 0},
            "yunqi-balcony-curtain": {"position": 0},
            "yunqi-xiaoai-speaker": {"volume": 20},
        },
    },
    {
        "id": "scene-garden", "name": "庭院晚风", "kind": "garden", "home_id": "home-hupan",
        "effects": {
            "hupan-garden-light": {"power": True, "brightness": 100, "colorTemp": 3000},
            "hupan-living-ac": {"power": True, "targetTemp": 24, "mode": "cool", "fanSpeed": "low"},
            "hupan-camera": {"power": True},
        },
    },
]

# ---------------------------------------------------------------------------
# 能耗（演示统计，自洽：7 天之和 = 总电量 = 各类别之和）
# ---------------------------------------------------------------------------

WEEKDAY_LABELS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
DEMO_ENERGY_TOTAL = 42.8
DEMO_ENERGY_PREVIOUS = 48.6
DEMO_DAILY_KWH = [5.8, 6.4, 5.2, 6.9, 7.3, 5.5, 5.7]
DEMO_ENERGY_BREAKDOWN: list[dict[str, Any]] = [
    {"name": "空调", "category": "air-conditioner", "kwh": 18.6},
    {"name": "照明", "category": "light", "kwh": 7.4},
    {"name": "加湿器", "category": "humidifier", "kwh": 6.2},
    {"name": "空气净化", "category": "purifier", "kwh": 4.8},
    {"name": "智能插座", "category": "outlet", "kwh": 3.1},
    {"name": "扫拖机器人", "category": "vacuum", "kwh": 1.7},
    {"name": "音箱", "category": "speaker", "kwh": 1.0},
]
DEMO_ENERGY_INSIGHT = "本周用电 42.8 kWh，比上周少了 5.8 kWh（约 12%）。空调是最大的用电来源，占 43%。"


def build_demo_energy(today: date | None = None) -> dict[str, Any]:
    """生成以 today 为最后一天的 7 天能耗序列（日期动态、从旧到新）。"""
    today = today or date.today()
    start = today - timedelta(days=len(DEMO_DAILY_KWH) - 1)
    daily = [
        {
            "label": WEEKDAY_LABELS[(start + timedelta(days=index)).weekday()],
            "date": (start + timedelta(days=index)).isoformat(),
            "kwh": kwh,
        }
        for index, kwh in enumerate(DEMO_DAILY_KWH)
    ]
    return {
        "available": True,
        "totalKwh": DEMO_ENERGY_TOTAL,
        "previousKwh": DEMO_ENERGY_PREVIOUS,
        "unit": "kWh",
        "daily": daily,
        "breakdown": deepcopy(DEMO_ENERGY_BREAKDOWN),
        "insight": DEMO_ENERGY_INSIGHT,
    }


# ---------------------------------------------------------------------------
# 设备洞察：用电 / 温湿度历史（演示数据，自洽且可复现）
# ---------------------------------------------------------------------------

# 每台有计量能力的设备：最近 7 天每日用电（kWh，最后一项是今天）＋历史累计读数。
DEMO_DEVICE_ENERGY: dict[str, dict[str, Any]] = {
    "yunqi-study-plug": {"profile": [0.42, 0.38, 0.45, 0.51, 0.39, 0.46, 0.49], "totalKwh": 128.6},
    "yunqi-entry-switch": {"profile": [0.22, 0.20, 0.25, 0.27, 0.21, 0.24, 0.29], "totalKwh": 42.35},
}

# 24 小时温湿度变化（最后一项为 0，确保序列终点等于当前读数）。
DEMO_TEMP_OFFSETS = [-1.8, -2.0, -2.2, -2.5, -2.3, -2.0, -1.6, -1.2, -0.9, -0.6, -0.3, 0.1,
                     0.4, 0.7, 0.9, 1.0, 0.8, 0.6, 0.4, 0.2, 0.0, -0.2, -0.1, 0.0]
DEMO_HUMIDITY_OFFSETS = [8, 7, 6, 5, 4, 3, 2, 1, 0, -1, -2, -3, -2, -1, 0, 1, 2, 3, 4, 5, 4, 3, 2, 0]


def _demo_energy_daily(profile: list[float], today: date | None = None) -> list[dict[str, Any]]:
    today = today or date.today()
    start = today - timedelta(days=len(profile) - 1)
    return [
        {
            "label": WEEKDAY_LABELS[(start + timedelta(days=index)).weekday()],
            "date": (start + timedelta(days=index)).isoformat(),
            "kwh": kwh,
        }
        for index, kwh in enumerate(profile)
    ]


def build_demo_energy_insight(device: dict[str, Any], today: date | None = None) -> dict[str, Any]:
    state = device.get("state", {})
    raw_power = state.get("powerW")
    current_power = None
    if isinstance(raw_power, (int, float)) and not isinstance(raw_power, bool):
        current_power = 0.0 if state.get("power") is False else float(raw_power)
    raw_total = state.get("energyKwh")
    total = float(raw_total) if isinstance(raw_total, (int, float)) and not isinstance(raw_total, bool) else None
    config = DEMO_DEVICE_ENERGY.get(str(device.get("id") or ""))
    if config is None:
        return {
            "available": False,
            "currentPowerW": current_power,
            "todayKwh": None,
            "weekKwh": None,
            "totalKwh": total,
            "unit": "kWh",
            "daily": [],
            "message": "这台设备没有计量模块或计量数据暂不可用；支持计量的插座和开关会在这里显示用电记录。",
        }
    daily = _demo_energy_daily(list(config["profile"]), today)
    return {
        "available": True,
        "currentPowerW": current_power,
        "todayKwh": daily[-1]["kwh"] if daily else None,
        "weekKwh": round(sum(item["kwh"] for item in daily), 2),
        "totalKwh": config["totalKwh"],
        "unit": "kWh",
        "daily": daily,
        "message": None,
    }


def _demo_series(current: float, offsets: list[float], labels: list[str], decimals: int = 0) -> list[dict[str, Any]]:
    points = []
    for label, offset in zip(labels, offsets):
        value = round(current + offset, decimals) if decimals else int(round(current + offset))
        points.append({"label": label, "value": value})
    return points


def build_demo_climate_insights(device: dict[str, Any], now: datetime | None = None) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if device.get("category") != "sensor":
        return None, None
    state = device.get("state", {})
    now = now or datetime.now()
    end = now.replace(minute=0, second=0, microsecond=0)
    start = end - timedelta(hours=23)
    labels = [(start + timedelta(hours=index)).strftime("%H:%M") for index in range(24)]
    result: list[dict[str, Any] | None] = []
    for state_key, offsets, unit, decimals in (
        ("temperature", DEMO_TEMP_OFFSETS, "°C", 1),
        ("humidity", DEMO_HUMIDITY_OFFSETS, "%", 0),
    ):
        current = state.get(state_key)
        if not isinstance(current, (int, float)) or isinstance(current, bool):
            result.append(None)
            continue
        points = _demo_series(float(current), offsets, labels, decimals)
        values = [float(point["value"]) for point in points]
        result.append({
            "available": True,
            "current": current,
            "unit": unit,
            "average": round(sum(values) / len(values), 1 if decimals else 0),
            "minimum": min(values),
            "maximum": max(values),
            "points": points,
            "message": None,
        })
    return result[0], result[1]


def build_demo_device_insight(device: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    temperature, humidity = build_demo_climate_insights(device, now)
    return {
        "deviceId": device["id"],
        "generatedAt": utc_now_iso(),
        "source": "demo",
        "energy": build_demo_energy_insight(device),
        "temperature": temperature,
        "humidity": humidity,
        "message": None,
    }


class DemoStore:
    """演示模式的内存状态机（线程安全）。"""

    def __init__(self) -> None:
        self._lock = RLock()
        self._devices: list[dict[str, Any]] = []
        self._device_by_id: dict[str, dict[str, Any]] = {}
        self._scene_by_id: dict[str, dict[str, Any]] = {}
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._devices = deepcopy(DEMO_DEVICES)
            self._device_by_id = {device["id"]: device for device in self._devices}
            self._scene_by_id = {scene["id"]: scene for scene in DEMO_SCENES}

    # ---- 输出视图 ----
    def _public_device(self, device: dict[str, Any]) -> dict[str, Any]:
        home = HOME_BY_ID[device["home_id"]]
        room = ROOM_BY_ID[device["room_id"]]
        return {
            "id": device["id"],
            "name": device["name"],
            "model": device["model"],
            "category": device["category"],
            "homeId": device["home_id"],
            "homeName": home["name"],
            "roomId": device["room_id"],
            "roomName": room["name"],
            "online": bool(device["online"]),
            "capabilities": deepcopy(device["capabilities"]),
            "state": deepcopy(device["state"]),
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            homes: list[dict[str, Any]] = []
            for home in DEMO_HOMES:
                home_devices = [d for d in self._devices if d["home_id"] == home["id"]]
                rooms = [
                    {
                        "id": room["id"],
                        "name": room["name"],
                        "deviceCount": sum(1 for d in home_devices if d["room_id"] == room["id"]),
                    }
                    for room in home["rooms"]
                ]
                homes.append({
                    "id": home["id"],
                    "name": home["name"],
                    "roomCount": len(rooms),
                    "deviceCount": len(home_devices),
                    "onlineCount": sum(1 for d in home_devices if d["online"]),
                    "rooms": rooms,
                })
            devices = [self._public_device(device) for device in self._devices]
            scenes = [
                {
                    "id": scene["id"],
                    "name": scene["name"],
                    "homeId": scene["home_id"],
                    "homeName": HOME_BY_ID[scene["home_id"]]["name"],
                    "kind": scene["kind"],
                }
                for scene in DEMO_SCENES
            ]
            return {
                "mode": "demo",
                "generatedAt": utc_now_iso(),
                "homes": homes,
                "devices": devices,
                "scenes": scenes,
                "energy": build_demo_energy(),
                "summary": {
                    "deviceCount": len(devices),
                    "onlineCount": sum(1 for device in devices if device["online"]),
                    "roomCount": sum(home["roomCount"] for home in homes),
                    "sceneCount": len(scenes),
                },
                "notices": [],
            }

    def device_insight(self, device_id: str) -> dict[str, Any]:
        with self._lock:
            device = self._device_by_id.get(device_id)
            if device is None:
                raise device_not_found()
            return build_demo_device_insight(device)

    # ---- 控制 ----
    def control(self, device_id: str, capability: str, value: Any) -> tuple[dict[str, Any], str]:
        with self._lock:
            device = self._device_by_id.get(device_id)
            if device is None:
                raise device_not_found()
            cap = next((item for item in device["capabilities"] if item["key"] == capability), None)
            if cap is None:
                raise capability_unsupported(f"「{device['name']}」不支持调节「{capability}」")
            if not cap.get("writable", False):
                raise capability_unsupported(f"「{device['name']}」的「{cap.get('label') or capability}」不支持控制")
            normalized = validate_capability_value(cap, value)
            if not device["online"]:
                raise device_offline(device["name"])
            device["state"][capability] = normalized
            return self._public_device(device), describe_value_change(cap, normalized)

    # ---- 场景 ----
    def run_scene(self, scene_id: str) -> str:
        with self._lock:
            scene = self._scene_by_id.get(scene_id)
            if scene is None:
                raise scene_not_found()
            for device_id, changes in scene["effects"].items():
                device = self._device_by_id.get(device_id)
                if device is None:
                    continue
                for capability, value in changes.items():
                    if capability in device["state"] or any(cap["key"] == capability for cap in device["capabilities"]):
                        device["state"][capability] = deepcopy(value)
            return "场景已执行"

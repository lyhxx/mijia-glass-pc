"""能力（Capability）的通用约束、取值校验与中文提示。demo 与真实适配层共用。"""
from __future__ import annotations

import math
from typing import Any

from .errors import ApiError

CAPABILITY_LABELS: dict[str, str] = {
    "power": "开关",
    "brightness": "亮度",
    "colorTemp": "色温",
    "targetTemp": "目标温度",
    "mode": "模式",
    "fanSpeed": "风速",
    "position": "开合度",
    "humidity": "湿度",
    "volume": "音量",
    "speed": "速度",
}

CAPABILITY_UNITS: dict[str, str] = {
    "brightness": "%",
    "colorTemp": "K",
    "targetTemp": "℃",
    "position": "%",
    "humidity": "%",
    "volume": "%",
}

# 规格里缺 value-range 时的兜底范围（也是契约给出的语义范围）
DEFAULT_RANGES: dict[str, dict[str, Any]] = {
    "brightness": {"min": 0, "max": 100, "step": 1},
    "colorTemp": {"min": 2700, "max": 6500, "step": 100},
    "targetTemp": {"min": 16, "max": 30, "step": 0.5},
    "position": {"min": 0, "max": 100, "step": 1},
    "humidity": {"min": 30, "max": 80, "step": 1},
    "volume": {"min": 0, "max": 100, "step": 1},
    "speed": {"min": 0, "max": 100, "step": 1},
}

# 契约要求 mode / fanSpeed / speed 使用 enum（state 值用 option.value 字符串）
ENUM_ONLY_KEYS = {"mode", "fanSpeed", "speed"}


def format_number(value: int | float) -> str:
    """把数值格式化成面向用户的短文本（24.0 -> 24，24.5 -> 24.5）。"""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return "%g" % value
    return str(value)


def validate_capability_value(capability: dict[str, Any], value: Any) -> Any:
    """校验控件的取值；不合法时抛出 422 INVALID_VALUE。返回原值（不做隐式类型转换）。"""
    key = str(capability.get("key") or "")
    label = str(capability.get("label") or CAPABILITY_LABELS.get(key) or key or "该能力")
    cap_type = capability.get("type")

    if cap_type == "boolean":
        if not isinstance(value, bool):
            raise ApiError(422, "INVALID_VALUE", f"「{label}」需要 true 或 false")
        return value

    if cap_type == "enum":
        options = capability.get("options") or []
        tokens = [str(opt.get("value")) for opt in options if isinstance(opt, dict)]
        if not isinstance(value, str) or value not in tokens:
            names = "、".join(str(opt.get("label") or opt.get("value")) for opt in options if isinstance(opt, dict))
            raise ApiError(422, "INVALID_VALUE", f"「{label}」只能选择：{names}" if names else f"「{label}」的取值不在可选范围内")
        return value

    if cap_type == "range":
        rng = capability.get("range") or {}
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ApiError(422, "INVALID_VALUE", f"「{label}」需要一个数值")
        try:
            number = float(value)
        except (OverflowError, ValueError):
            raise ApiError(422, "INVALID_VALUE", f"「{label}」需要一个有效数值") from None
        if not math.isfinite(number):
            raise ApiError(422, "INVALID_VALUE", f"「{label}」需要一个有效数值")
        try:
            low = float(rng.get("min"))
            high = float(rng.get("max"))
            step = float(rng.get("step", 1))
        except (TypeError, ValueError):
            raise ApiError(422, "INVALID_VALUE", f"「{label}」的取值约束缺失，暂时无法控制") from None
        if step <= 0:
            step = 1.0
        unit = str(rng.get("unit") or CAPABILITY_UNITS.get(key) or "")
        if number < low - 1e-9 or number > high + 1e-9:
            raise ApiError(422, "INVALID_VALUE", f"「{label}」需要在 {format_number(low)}–{format_number(high)}{unit} 之间")
        steps = (number - low) / step
        if abs(steps - round(steps)) > 1e-6:
            raise ApiError(422, "INVALID_VALUE", f"「{label}」需要按 {format_number(step)} 的步进调整")
        return value

    raise ApiError(422, "INVALID_VALUE", f"「{label}」的取值不受支持")


def describe_value_change(capability: dict[str, Any], value: Any) -> str:
    """生成控制成功后的中文 message（例如 已调至 60%）。"""
    key = str(capability.get("key") or "")
    label = str(capability.get("label") or CAPABILITY_LABELS.get(key) or key)

    if key == "power":
        return "已开启" if value else "已关闭"
    if key == "brightness":
        return f"已调至 {format_number(value)}%"
    if key == "colorTemp":
        return f"色温已调至 {format_number(value)}K"
    if key == "targetTemp":
        return f"温度已调至 {format_number(value)}℃"
    if key == "position":
        return f"开合度已调至 {format_number(value)}%"
    if key == "humidity":
        return f"湿度已调至 {format_number(value)}%"
    if key == "volume":
        return f"音量已调至 {format_number(value)}%"
    if key in ("mode", "fanSpeed", "speed"):
        option_label = next(
            (str(opt.get("label") or opt.get("value")) for opt in capability.get("options") or []
             if isinstance(opt, dict) and str(opt.get("value")) == str(value)),
            str(value),
        )
        if key == "mode":
            return f"模式已切换为{option_label}"
        if key == "fanSpeed":
            return f"风速已调至{option_label}"
        return f"速度已调至{option_label}"
    return f"{label}已更新"

"""Pydantic 模型：与 docs/API_CONTRACT.md 对齐（JSON 字段为 camelCase）。

服务内部以 camelCase dict 构造数据，路由用这些模型做响应校验/序列化，
因此契约字段名、可选字段省略与可空字段保留都由模型统一保证。
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Number = int | float
StateValue = bool | int | float | str
Mode = Literal["welcome", "real", "demo"]
DeviceCategory = Literal[
    "light", "air-conditioner", "curtain", "purifier", "humidifier", "fan", "switch",
    "outlet", "sensor", "vacuum", "speaker", "heater", "pet-feeder", "gateway",
    "lock", "camera", "other",
]
CapabilityKey = Literal[
    "power", "brightness", "colorTemp", "targetTemp", "mode", "fanSpeed",
    "position", "humidity", "volume", "speed",
]
QrStatus = Literal["waiting", "authenticated", "failed", "expired"]


def _to_camel(value: str) -> str:
    head, *tail = value.split("_")
    return head + "".join(part[:1].upper() + part[1:] for part in tail)


def _is_none(value: Any) -> bool:
    return value is None


class APIModel(BaseModel):
    model_config = ConfigDict(alias_generator=_to_camel, populate_by_name=True, extra="ignore")


class Account(APIModel):
    nickname: str
    user_id: str


class HealthResponse(APIModel):
    ok: Literal[True] = True
    version: str
    pid: int


class StatusResponse(APIModel):
    ok: Literal[True] = True
    version: str
    mode: Mode
    authenticated: bool
    account: Account | None
    demo_available: Literal[True] = True
    mijia_api_version: str


class Room(APIModel):
    id: str
    name: str
    device_count: int


class Home(APIModel):
    id: str
    name: str
    room_count: int
    device_count: int
    online_count: int
    rooms: list[Room]


class CapabilityRange(APIModel):
    min: Number
    max: Number
    step: Number
    unit: str | None = Field(default=None, exclude_if=_is_none)


class CapabilityOption(APIModel):
    value: str
    label: str


class Capability(APIModel):
    key: CapabilityKey
    type: Literal["boolean", "range", "enum"]
    label: str
    writable: bool
    range: CapabilityRange | None = Field(default=None, exclude_if=_is_none)
    options: list[CapabilityOption] | None = Field(default=None, exclude_if=_is_none)


class Device(APIModel):
    id: str
    name: str
    model: str
    category: DeviceCategory
    home_id: str
    home_name: str
    room_id: str
    room_name: str
    online: bool
    shared: bool | None = Field(default=None, exclude_if=_is_none)
    capabilities: list[Capability] = Field(default_factory=list)
    state: dict[str, StateValue] = Field(default_factory=dict)


class Scene(APIModel):
    id: str
    name: str
    home_id: str
    home_name: str
    kind: str


class EnergyDay(APIModel):
    label: str
    date: str
    kwh: Number


class EnergyBreakdown(APIModel):
    name: str
    category: DeviceCategory
    kwh: Number


class EnergySummary(APIModel):
    available: bool
    total_kwh: Number
    previous_kwh: Number | None
    unit: str
    daily: list[EnergyDay]
    breakdown: list[EnergyBreakdown]
    insight: str


class InsightPoint(APIModel):
    label: str
    value: Number


class EnergyInsight(APIModel):
    available: bool
    current_power_w: Number | None = None
    today_kwh: Number | None = None
    week_kwh: Number | None = None
    total_kwh: Number | None = None
    unit: str = "kWh"
    daily: list[EnergyDay] = Field(default_factory=list)
    message: str | None = None


class ClimateInsight(APIModel):
    available: bool
    current: Number | None = None
    unit: str
    average: Number | None = None
    minimum: Number | None = None
    maximum: Number | None = None
    points: list[InsightPoint] = Field(default_factory=list)
    message: str | None = None


class DeviceInsight(APIModel):
    device_id: str
    generated_at: str
    source: Literal["demo", "mijia", "unavailable"]
    energy: EnergyInsight
    temperature: ClimateInsight | None = None
    humidity: ClimateInsight | None = None
    message: str | None = None


class SnapshotSummary(APIModel):
    device_count: int
    online_count: int
    room_count: int
    scene_count: int


class Snapshot(APIModel):
    mode: Literal["real", "demo"]
    generated_at: str
    homes: list[Home]
    devices: list[Device]
    scenes: list[Scene]
    energy: EnergySummary
    summary: SnapshotSummary
    notices: list[str]


class ControlRequest(APIModel):
    capability: str
    value: Any


class ControlResponse(APIModel):
    device: Device
    message: str


class SceneRunResponse(APIModel):
    ok: bool
    message: str


class QrStartResponse(APIModel):
    session_id: str | None
    status: QrStatus
    qr_svg: str | None
    message: str
    expires_in_seconds: int


class QrPollResponse(APIModel):
    status: QrStatus
    message: str


class DemoEnterResponse(APIModel):
    status: StatusResponse
    snapshot: Snapshot


class ErrorBody(APIModel):
    code: str
    message: str


class ErrorEnvelope(APIModel):
    error: ErrorBody

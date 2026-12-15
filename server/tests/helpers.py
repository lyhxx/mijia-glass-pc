"""测试辅助：fake mijiaAPI / fake 规格客户端 / 构造 spec / fake 时钟。"""
from __future__ import annotations

import copy
import json
import threading
import time
from pathlib import Path
from typing import Any, Callable

from app.config import Settings
from app.main import create_app
from app.mijia_service import BackendService

REQUIRED_KEYS = {"ua", "ssecurity", "userId", "cUserId", "serviceToken"}


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = float(start)

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += float(seconds)


def wait_until(predicate: Callable[[], bool], timeout: float = 5.0, interval: float = 0.01) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return bool(predicate())


def auth_payload(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "ua": "fake-ua",
        "ssecurity": "fake-ssecurity",
        "userId": "10001",
        "cUserId": "cuser-10001",
        "serviceToken": "fake-service-token",
        "passToken": "fake-pass-token",
        "nickname": "测试账号",
    }
    data.update(overrides)
    return data


def write_auth(auth_path: Path, **overrides: Any) -> dict[str, Any]:
    auth_path.parent.mkdir(parents=True, exist_ok=True)
    data = auth_payload(**overrides)
    auth_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


# ---------------------------------------------------------------------------
# 构造 spec（与 miot-spec-v2 instance 的原始 JSON 同构）
# ---------------------------------------------------------------------------


def prop(iid: int, ptype: str, fmt: str = "uint8", access: tuple[str, ...] = ("read", "write"), **extra: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "iid": iid,
        "type": f"urn:miot-spec-v2:property:{ptype}:00000006:test:1",
        "description": extra.pop("description", ptype),
        "format": fmt,
        "access": list(access),
    }
    data.update(extra)
    return data


def service(iid: int, stype: str, properties: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "iid": iid,
        "type": f"urn:miot-spec-v2:service:{stype}:00007802:test:1",
        "description": stype,
        "properties": properties,
    }


def make_spec(device_type: str, *services: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": f"urn:miot-spec-v2:device:{device_type}:0000A001:test:1",
        "description": f"Test {device_type}",
        "services": list(services),
    }


SPEC_LIGHT = "urn:miot-spec-v2:device:light:0000A001:test-light:1"
SPEC_AC = "urn:miot-spec-v2:device:air-conditioner:0000A004:test-ac:1"
SPEC_SENSOR = "urn:miot-spec-v2:device:sensor:0000A00D:test-sensor:1"
SPEC_READONLY_LIGHT = "urn:miot-spec-v2:device:light:0000A001:test-ro-light:1"
SPEC_PLAIN = "urn:miot-spec-v2:device:other:0000A099:test-plain:1"


def light_spec(device_type: str = "light") -> dict[str, Any]:
    return make_spec(
        device_type,
        service(1, "device-information", [
            prop(1, "manufacturer", "string", ("read",)),
            prop(2, "model", "string", ("read",)),
        ]),
        service(2, "light", [
            prop(1, "on", "bool", ("read", "write"), description="Switch Status"),
            prop(2, "brightness", "uint8", ("read", "write", "notify"),
                 unit="percentage", **{"value-range": [0, 100, 1]}, description="Brightness"),
            prop(3, "color-temperature", "uint32", ("read", "write", "notify"),
                 unit="kelvin", **{"value-range": [2700, 6500, 100]}, description="Color Temperature"),
        ]),
        # 指示灯的同名 on 属性不能覆盖主灯的 on
        service(3, "indicator-light", [prop(1, "on", "bool", ("read", "write"))]),
    )


def ac_spec() -> dict[str, Any]:
    return make_spec(
        "air-conditioner",
        service(2, "air-conditioner", [
            prop(1, "on", "bool", ("read", "write")),
            prop(2, "mode", "uint8", ("read", "write"), **{
                "value-list": [
                    {"value": 2, "description": "Cool", "comment": "制冷"},
                    {"value": 5, "description": "Heat", "comment": "制热"},
                ],
            }),
            prop(4, "target-temperature", "float", ("read", "write"),
                 unit="celsius", **{"value-range": [16, 31, 0.5]}),
        ]),
        service(3, "fan-control", [
            prop(2, "fan-level", "uint8", ("read", "write"), **{
                "value-list": [
                    {"value": 0, "description": "Auto", "comment": "自动"},
                    {"value": 1, "description": "Level1", "comment": "一档"},
                ],
            }),
            prop(4, "vertical-swing", "bool", ("read", "write")),
        ]),
        service(4, "environment", [
            prop(7, "temperature", "float", ("read",), unit="celsius", **{"value-range": [-30, 100, 0.1]}),
        ]),
    )


def sensor_spec() -> dict[str, Any]:
    return make_spec(
        "sensor",
        service(2, "environment", [
            prop(7, "temperature", "float", ("read",), unit="celsius"),
            prop(8, "relative-humidity", "uint8", ("read",), unit="percentage"),
            prop(9, "pm2.5-density", "uint16", ("read",)),
            prop(10, "battery-level", "uint8", ("read",)),
            prop(11, "humidity", "uint8", ("read",)),
        ]),
    )


def readonly_light_spec() -> dict[str, Any]:
    return make_spec(
        "light",
        service(2, "light", [
            prop(1, "on", "bool", ("read",)),
            prop(2, "brightness", "uint8", ("read",), **{"value-range": [0, 100, 1]}),
        ]),
    )


def plain_spec() -> dict[str, Any]:
    return make_spec("other", service(2, "other", [prop(1, "manufacturer", "string", ("read",))]))


def all_specs() -> dict[str, dict[str, Any]]:
    return {
        SPEC_LIGHT: light_spec(),
        SPEC_AC: ac_spec(),
        SPEC_SENSOR: sensor_spec(),
        SPEC_READONLY_LIGHT: readonly_light_spec(),
        SPEC_PLAIN: plain_spec(),
    }


# ---------------------------------------------------------------------------
# 构造 homes / devices（真实接口的常见字段）
# ---------------------------------------------------------------------------


def sample_homes() -> list[dict[str, Any]]:
    return [
        {
            "id": "h1", "name": "测试之家", "uid": 1,
            "roomlist": [
                {"id": "r1", "name": "客厅", "dids": ["did-light-1", "did-sensor-1", "did-offline-1", "did-ro-light-1"]},
                {"id": "r2", "name": "卧室", "dids": ["did-ac-1"]},
                {"id": "r3", "name": "空房间", "dids": []},
            ],
        },
        {
            "id": "h2", "name": "第二套房", "uid": 1,
            "roomlist": [
                {"id": "r4", "name": "书房", "dids": ["did-plain-1"]},
            ],
        },
    ]


def own_devices() -> list[dict[str, Any]]:
    return [
        {"did": "did-light-1", "name": "客厅主灯", "model": "yeelink.light.test", "spec_type": SPEC_LIGHT,
         "home_id": "h1", "isOnline": True},
        {"did": "did-sensor-1", "name": "温湿度计", "model": "miaomiaoce.sensor_ht.t2", "spec_type": SPEC_SENSOR,
         "home_id": "h1", "isOnline": True},
        {"did": "did-ac-1", "name": "卧室空调", "model": "xiaomi.aircondition.test", "spec_type": SPEC_AC,
         "home_id": "h1", "isOnline": True},
        {"did": "did-offline-1", "name": "离线灯", "model": "yeelink.light.test", "spec_type": SPEC_LIGHT,
         "home_id": "h1", "isOnline": False},
        {"did": "did-ro-light-1", "name": "只读灯", "model": "yeelink.light.ro", "spec_type": SPEC_READONLY_LIGHT,
         "home_id": "h1", "isOnline": True},
        {"did": "did-orphan-1", "name": "未分配设备", "model": "unknown.thing", "spec_type": SPEC_PLAIN,
         "home_id": "h1", "isOnline": True},
        {"did": "did-plain-1", "name": "书房小物", "model": "unknown.thing", "spec_type": SPEC_PLAIN,
         "home_id": "h2", "isOnline": True},
    ]


def shared_devices() -> list[dict[str, Any]]:
    return [
        {"did": "did-shared-1", "name": "共享台灯", "model": "yeelink.light.shared", "spec_type": SPEC_LIGHT,
         "home_id": "shared", "isOnline": True, "owner": True},
    ]


def sample_scenes() -> list[dict[str, Any]]:
    return [
        {"scene_id": "s-morning", "name": "晨起模式", "home_id": "h1"},
        {"scene_id": "s-movie", "name": "观影模式", "home_id": "h1"},
        {"scene_id": "s-custom", "name": "周末小憩", "home_id": "h2"},
    ]


def sample_prop_values() -> dict[tuple[str, int, int], Any]:
    return {
        ("did-light-1", 2, 1): True,
        ("did-light-1", 2, 2): 42,
        ("did-light-1", 2, 3): 3800,
        ("did-ac-1", 2, 1): True,
        ("did-ac-1", 2, 2): 2,
        ("did-ac-1", 2, 4): 24.5,
        ("did-ac-1", 3, 2): 1,
        ("did-ac-1", 3, 4): False,
        ("did-ac-1", 4, 7): 25.2,
        ("did-sensor-1", 2, 7): 23.4,
        ("did-sensor-1", 2, 8): 55,
        ("did-sensor-1", 2, 9): 18,
        ("did-sensor-1", 2, 10): 86,
        ("did-sensor-1", 2, 11): 99,
        ("did-shared-1", 2, 1): True,
        ("did-shared-1", 2, 2): 70,
        ("did-shared-1", 2, 3): 4000,
        ("did-ro-light-1", 2, 1): True,
        ("did-ro-light-1", 2, 2): 30,
    }


# ---------------------------------------------------------------------------
# Fake mijiaAPI
# ---------------------------------------------------------------------------


class FakeApiState:
    def __init__(self) -> None:
        self.available = True
        self.available_calls = 0
        self.homes_calls = 0
        self.devices_calls = 0
        self.shared_calls = 0
        self.scenes_calls = 0
        self.available_error: BaseException | None = None
        self.homes = sample_homes()
        self.devices = own_devices()
        self.shared = shared_devices()
        self.scenes = sample_scenes()
        self.props = sample_prop_values()
        self.prop_codes: dict[tuple[str, int, int], int] = {}
        self.prop_calls: list[list[dict[str, Any]]] = []
        self.props_errors: Any = None  # None / 异常 / 异常列表（逐次弹出）
        self.homes_error: BaseException | None = None
        self.devices_error: BaseException | None = None
        self.shared_error: BaseException | None = None
        self.scenes_error: BaseException | None = None
        self.set_calls: list[dict[str, Any]] = []
        self.set_error: BaseException | None = None
        self.set_code = 0
        self.set_override: dict[str, Any] | None = None
        self.run_scene_calls: list[tuple[str, str]] = []
        self.run_scene_result: Any = True
        self.run_scene_error: BaseException | None = None
        self.qr_calls = 0
        self.qr_queue: list[Any] = []
        self.qr_get_error: BaseException | None = None
        self.qr_complete_calls: list[str] = []
        self.qr_completed_calls: list[str] = []
        self.qr_gates: dict[str, threading.Event] = {}
        self.qr_errors: dict[str, BaseException] = {}
        self.qr_auth: dict[str, dict[str, Any]] = {}
        self.created: list[dict[str, Any]] = []


class FakeMijiaAPI:
    """够用的 mijiaAPI 替身：QR 两个私有方法 + 快照/控制/场景公开方法。"""

    def __init__(self, state: FakeApiState, auth_path: Any) -> None:
        self.state = state
        self.auth_data_path = Path(auth_path)
        self.auth_data: dict[str, Any] = {}
        state.created.append({"path": str(self.auth_data_path), "staging": "qr-staging" in str(self.auth_data_path)})
        if self.auth_data_path.exists():
            # 与真实 mijiaAPI 一样：auth.json 损坏时构造会抛 JSONDecodeError，由服务决定如何降级
            self.auth_data = json.loads(self.auth_data_path.read_text(encoding="utf-8"))

    # --- 认证 ---
    @property
    def available(self) -> bool:
        self.state.available_calls += 1
        if self.state.available_error is not None:
            raise self.state.available_error
        return bool(self.state.available)

    def _get_qr_login_data(self) -> dict[str, Any]:
        self.state.qr_calls += 1
        if self.state.qr_get_error is not None:
            raise self.state.qr_get_error
        if self.state.qr_queue:
            item = self.state.qr_queue.pop(0)
            return dict(item) if isinstance(item, dict) else item
        return {"refreshed": True}

    def _complete_qr_login(self, login_data: dict[str, Any]) -> dict[str, Any]:
        ident = str(login_data.get("id") or f"qr-{len(self.state.qr_complete_calls) + 1}")
        self.state.qr_complete_calls.append(ident)
        gate = self.state.qr_gates.get(ident)
        if gate is not None:
            gate.wait(timeout=10)
        error = self.state.qr_errors.get(ident)
        if error is not None:
            raise error
        auth = self.state.qr_auth.get(ident) or auth_payload(
            userId=f"user-{ident}", cUserId=f"cuser-{ident}", nickname=f"用户{ident}",
        )
        self.auth_data.update(auth)
        self.auth_data_path.parent.mkdir(parents=True, exist_ok=True)
        self.auth_data_path.write_text(json.dumps(self.auth_data, ensure_ascii=False), encoding="utf-8")
        self.state.qr_completed_calls.append(ident)
        return dict(self.auth_data)

    # --- 读 ---
    def _maybe_error(self, attr: str) -> None:
        error = getattr(self.state, attr)
        if error is not None:
            raise error

    def get_homes_list(self) -> list[dict[str, Any]]:
        self.state.homes_calls += 1
        self._maybe_error("homes_error")
        return copy.deepcopy(self.state.homes)

    def get_devices_list(self) -> list[dict[str, Any]]:
        self.state.devices_calls += 1
        self._maybe_error("devices_error")
        return copy.deepcopy(self.state.devices)

    def get_shared_devices_list(self) -> list[dict[str, Any]]:
        self.state.shared_calls += 1
        self._maybe_error("shared_error")
        return copy.deepcopy(self.state.shared)

    def get_scenes_list(self) -> list[dict[str, Any]]:
        self.state.scenes_calls += 1
        self._maybe_error("scenes_error")
        return copy.deepcopy(self.state.scenes)

    def get_devices_prop(self, data: Any) -> list[dict[str, Any]]:
        if not isinstance(data, list):
            data = [data]
        self.state.prop_calls.append(copy.deepcopy(data))
        errors = self.state.props_errors
        error = None
        if isinstance(errors, list):
            error = errors.pop(0) if errors else None
        elif errors is not None:
            error = errors
        if error is not None:
            raise error
        results: list[dict[str, Any]] = []
        for query in data:
            did = str(query.get("did"))
            siid = int(query.get("siid", -1))
            piid = int(query.get("piid", -1))
            key = (did, siid, piid)
            code = int(self.state.prop_codes.get(key, 0))
            item: dict[str, Any] = {"did": did, "siid": siid, "piid": piid, "code": code}
            if code == 0:
                item["value"] = copy.deepcopy(self.state.props.get(key))
            else:
                item["message"] = "属性读取失败"
            results.append(item)
        return results

    # --- 写 ---
    def set_devices_prop(self, data: Any) -> Any:
        if isinstance(data, dict):
            params = [data]
            single = True
        else:
            params = list(data)
            single = False
        self.state.set_calls.extend(copy.deepcopy(params))
        if self.state.set_error is not None:
            raise self.state.set_error
        results: list[dict[str, Any]] = []
        for item in params:
            result: dict[str, Any] = {
                "did": item.get("did"), "siid": item.get("siid"), "piid": item.get("piid"),
                "code": int(self.state.set_code), "message": "成功",
            }
            if self.state.set_override:
                result.update(self.state.set_override)
            results.append(result)
        if single:
            return results[0] if len(results) == 1 else results
        return results

    def run_scene(self, scene_id: str, home_id: str) -> Any:
        self.state.run_scene_calls.append((str(scene_id), str(home_id)))
        if self.state.run_scene_error is not None:
            raise self.state.run_scene_error
        result = self.state.run_scene_result
        return result(scene_id, home_id) if callable(result) else result


def make_api_factory(state: FakeApiState) -> Callable[[Path], FakeMijiaAPI]:
    def factory(auth_path: Any) -> FakeMijiaAPI:
        return FakeMijiaAPI(state, auth_path)
    return factory


# ---------------------------------------------------------------------------
# Fake 规格客户端（不联网）
# ---------------------------------------------------------------------------


class FakeSpecClient:
    def __init__(self, specs: dict[str, Any] | None = None, failing: set[str] | None = None) -> None:
        self.specs = dict(specs or {})
        self.failing = set(failing or ())
        self.calls: list[list[str]] = []

    def get_many(self, spec_types: list[str]) -> dict[str, Any]:
        self.calls.append(list(spec_types))
        return {
            spec_type: (None if spec_type in self.failing else self.specs.get(spec_type))
            for spec_type in spec_types
        }


# ---------------------------------------------------------------------------
# 组装 app
# ---------------------------------------------------------------------------


def build_service(
    tmp_path: Path,
    *,
    demo: bool = False,
    state: FakeApiState | None = None,
    specs: FakeSpecClient | None = None,
    clock: Callable[[], float] | None = None,
    settings_kwargs: dict[str, Any] | None = None,
) -> tuple[Any, BackendService]:
    settings = Settings(data_dir=Path(tmp_path) / "data", demo=demo, **(settings_kwargs or {}))
    service = BackendService(
        settings,
        api_factory=make_api_factory(state or FakeApiState()),
        spec_client=specs if specs is not None else FakeSpecClient(all_specs()),
        clock=clock,
    )
    app = create_app(settings, service=service)
    return app, service

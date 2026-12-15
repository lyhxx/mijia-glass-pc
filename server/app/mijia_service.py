"""后端核心服务：会话模式（welcome/real/demo）、真实米家适配、QR 登录状态机。

并发模型：
- 一把 RLock 保护模式 / api 实例 / 快照缓存 / QR 会话等共享状态，所有主 api 调用都在锁内串行执行。
- QR 长轮询在后台 daemon 线程里，用独立的 staging auth 文件与独立 api 实例，等待期间不持有锁；
  成功后先校验“仍是当前且未过期的 waiting 会话”，再原子替换 data-dir/auth.json、切换主 api 实例并清缓存。
- 因此过期的/被替换的 QR 会话即使扫码成功也不会影响当前模式。
"""
from __future__ import annotations

import io
import json
import logging
import math
import os
import re
import shutil
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import qrcode
import requests
from qrcode.image.svg import SvgPathFillImage

try:  # mijiaAPI 5.0.0
    from mijiaAPI import APIError, LoginError, mijiaAPI
    from mijiaAPI import __version__ as MIJIA_API_VERSION
except Exception:  # pragma: no cover - 依赖缺失时才走到这里
    APIError = LoginError = Exception  # type: ignore[assignment,misc]
    mijiaAPI = None  # type: ignore[assignment]
    MIJIA_API_VERSION = "unknown"

from .capabilities import describe_value_change, validate_capability_value
from .config import Settings
from .demo_data import DEMO_ACCOUNT, DemoStore
from .errors import (
    ApiError,
    auth_required,
    capability_unsupported,
    device_not_found,
    device_offline,
    internal_error,
    mijia_error,
    no_active_session,
    qr_failed,
    qr_session_not_found,
    scene_failed,
    scene_not_found,
)
from .mijia_adapter import (
    ParsedSpec,
    account_from_auth,
    apply_prop_values,
    build_homes,
    build_real_energy,
    build_room_index,
    build_scenes,
    category_for_device,
    localize_device_name,
    parse_spec,
    parse_statistics_entries,
    raw_value_for_write,
)
from .spec_client import SpecClient
from .timeutil import utc_now_iso

logger = logging.getLogger("mijia_glass.service")

REQUIRED_AUTH_KEYS = frozenset({"ua", "ssecurity", "userId", "cUserId", "serviceToken"})
AUTH_API_ERROR_CODES = frozenset({-10020, -10030})
API_ERROR_CODE_RE = re.compile(r"code:\s*(-?\d+)")
QR_DEFAULT_MESSAGE = "请使用米家 App 扫描二维码"
QR_EXPIRED_MESSAGE = "二维码已过期，请重新获取"
QR_SUCCESS_MESSAGE = "登录成功"


def render_qr_svg(data: str) -> str:
    """用 qrcode 在本地生成完整 SVG（带白色底，直接用字符串返回）。"""
    image = qrcode.make(
        data,
        image_factory=SvgPathFillImage,
        box_size=10,
        border=2,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
    )
    buffer = io.BytesIO()
    image.save(buffer)
    return buffer.getvalue().decode("utf-8")


def _mijia_api_version() -> str:
    value = str(MIJIA_API_VERSION or "unknown")
    return value or "unknown"


def _as_bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "online"}
    return bool(value)


def _safe_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _number_or_none(value: Any) -> float | int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(float(value)) else None


WEEKDAY_CN = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


@dataclass(frozen=True)
class EnergyStatProfile:
    """经核对的单一型号云端用电统计口径（原始值 × scale = kWh）。"""

    key: str
    data_type: str
    scale: float


# 只收录已经核对过官方换算的型号。宁可暂时不显示，也不把原始报价当度。
# cuco.plug.v3（米家智能插座3）：规格写明 power-consumption 单位 0.01 kWh，
# 米家插件按日统计的算法是 stat_day_v3 的原始值 × 0.01。
ENERGY_STAT_PROFILES: dict[str, EnergyStatProfile] = {
    "cuco.plug.v3": EnergyStatProfile(key="11.1", data_type="stat_day_v3", scale=0.01),
}


def _api_error_code(exc: BaseException) -> int | None:
    match = API_ERROR_CODE_RE.search(str(exc))
    return int(match.group(1)) if match else None


@dataclass
class QrSession:
    id: str
    created_at: float
    expires_at: float
    status: str = "waiting"
    message: str = QR_DEFAULT_MESSAGE
    qr_svg: str | None = None
    login_data: dict[str, Any] | None = None


class BackendService:
    """一个进程内唯一的后端服务实例。"""

    def __init__(
        self,
        settings: Settings,
        *,
        api_factory: Callable[[Path], Any] | None = None,
        spec_http_get: Callable[..., Any] | None = None,
        spec_client: Any | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.settings = settings
        self._data_dir = settings.ensure_data_dir()
        self._auth_path = self._data_dir / "auth.json"
        self._staging_root = self._data_dir / "qr-staging"
        self._api_factory = api_factory or (lambda path: mijiaAPI(str(path)))
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._version = settings.version
        self._demo = DemoStore()
        self._api: Any = None
        self._account: dict[str, str] | None = None
        self._authenticated = False
        self._mode = "welcome"
        self._snapshot_cache: dict[str, Any] | None = None
        self._device_specs: dict[str, ParsedSpec] = {}
        self._qr_sessions: dict[str, QrSession] = {}
        self._qr_current_id: str | None = None
        self._epoch = 0
        self._closed = False
        self._specs = spec_client or SpecClient(
            self._data_dir,
            http_get=spec_http_get,
            ttl_seconds=settings.spec_ttl,
            timeout=settings.spec_fetch_timeout,
            max_workers=settings.spec_fetch_concurrency,
        )
        self._mijia_version = _mijia_api_version()
        self._bootstrap()

    # ------------------------------------------------------------------
    # 启动 / 状态
    # ------------------------------------------------------------------
    def _bootstrap(self) -> None:
        self._remove_stale_staging()
        if self.settings.demo:
            with self._lock:
                self._mode = "demo"
                self._demo.reset()
            return
        api = None
        with self._lock:
            if self._auth_path.exists():
                try:
                    api = self._api_factory(self._auth_path)
                except Exception as exc:
                    logger.warning("读取 auth.json 失败: %s", type(exc).__name__)
                    api = None
                if api is not None:
                    self._api = api
                    self._account = account_from_auth(getattr(api, "auth_data", None))
        if api is not None:
            self._probe_available(api)

    def _remove_stale_staging(self) -> None:
        try:
            if self._staging_root.exists():
                shutil.rmtree(self._staging_root, ignore_errors=True)
        except OSError:
            pass

    def _probe_available(self, api: Any) -> None:
        """启动时探测 available：最多等 available_probe_timeout 秒，超时则先停在 welcome，
        后台探测完成后若无用户操作（epoch 未变）会自动切到 real。
        """
        epoch = self._epoch
        timeout = float(self.settings.available_probe_timeout)

        def probe() -> None:
            try:
                ok = bool(api.available)
            except Exception:
                ok = False
            with self._lock:
                if self._api is api and self._epoch == epoch and self._mode == "welcome":
                    self._authenticated = ok
                    if ok:
                        self._mode = "real"
                        self._snapshot_cache = None

        thread = threading.Thread(target=probe, daemon=True, name="mijia-available-probe")
        thread.start()
        thread.join(timeout)

    def _status_locked(self) -> dict[str, Any]:
        base: dict[str, Any] = {
            "ok": True,
            "version": self._version,
            "mode": self._mode,
            "authenticated": False,
            "account": None,
            "demoAvailable": True,
            "mijiaApiVersion": self._mijia_version,
        }
        if self._mode == "demo":
            base["account"] = dict(DEMO_ACCOUNT)
            return base
        if self._mode == "real":
            base["authenticated"] = True
            base["account"] = self._account or account_from_auth(getattr(self._api, "auth_data", None))
            return base
        authenticated = bool(self._authenticated and self._api is not None)
        base["authenticated"] = authenticated
        base["account"] = self._account if authenticated else None
        return base

    def status(self) -> dict[str, Any]:
        with self._lock:
            return self._status_locked()

    # ------------------------------------------------------------------
    # 演示模式 / 会话
    # ------------------------------------------------------------------
    def enter_demo(self) -> dict[str, Any]:
        with self._lock:
            previous = self._mode
            self._cancel_waiting_qr_locked("已切换模式，请重新获取二维码")
            if previous != "demo":
                self._demo.reset()
            self._mode = "demo"
            self._epoch += 1
            self._snapshot_cache = None
            self._device_specs = {}
            return {"status": self._status_locked(), "snapshot": self._demo.snapshot()}

    def leave_session(self) -> dict[str, Any]:
        with self._lock:
            previous = self._mode
            if previous == "demo":
                self._demo.reset()
                self._mode = "welcome"
                self._epoch += 1
                self._cancel_waiting_qr_locked("已退出演示模式，请重新获取二维码")
            elif previous == "real":
                # 保留凭据（_api / auth.json / _authenticated），仅结束当前视图
                self._mode = "welcome"
                self._snapshot_cache = None
                self._device_specs = {}
                self._epoch += 1
                self._cancel_waiting_qr_locked("已退出当前模式，请重新获取二维码")
            return self._status_locked()

    def logout(self) -> dict[str, Any]:
        with self._lock:
            self._cancel_waiting_qr_locked("登录已取消，请重新获取二维码")
            try:
                if self._auth_path.exists():
                    self._auth_path.unlink()
            except OSError as exc:
                logger.error("删除 auth.json 失败: %s", type(exc).__name__)
                raise internal_error("退出登录失败，请稍后重试") from None
            self._api = None
            self._account = None
            self._authenticated = False
            self._mode = "welcome"
            self._snapshot_cache = None
            self._device_specs = {}
            self._epoch += 1
            self._demo.reset()
            return self._status_locked()

    # ------------------------------------------------------------------
    # 真实快照
    # ------------------------------------------------------------------
    def _available(self, api: Any) -> bool:
        try:
            return bool(api.available)
        except Exception:
            return False

    def _mark_auth_lost_locked(self) -> None:
        """认证失效：回到 welcome，保留 auth 文件（之后 QR 可尝试刷新）。"""
        self._authenticated = False
        self._mode = "welcome"
        self._snapshot_cache = None
        self._device_specs = {}
        self._epoch += 1

    def _mark_authenticated_locked(self, api: Any) -> None:
        self._api = api
        self._account = account_from_auth(getattr(api, "auth_data", None))
        self._authenticated = True
        self._mode = "real"
        self._snapshot_cache = None
        self._device_specs = {}
        self._epoch += 1

    def _is_auth_exception(self, exc: BaseException) -> bool:
        if isinstance(exc, LoginError):
            return True
        if isinstance(exc, APIError):
            return _api_error_code(exc) in AUTH_API_ERROR_CODES
        return False

    def _raise_api_exception_locked(self, exc: BaseException) -> None:
        """把米家库/网络异常统一映射为 ApiError；认证类会顺带把模式切回 welcome。永远抛出。"""
        if isinstance(exc, ApiError):
            raise exc
        logger.warning("米家接口调用失败: %s", type(exc).__name__)
        if isinstance(exc, LoginError):
            self._mark_auth_lost_locked()
            raise auth_required()
        if isinstance(exc, APIError):
            if _api_error_code(exc) in AUTH_API_ERROR_CODES:
                self._mark_auth_lost_locked()
                raise auth_required()
            raise mijia_error("米家服务返回了错误，请稍后重试")
        if isinstance(exc, requests.RequestException):
            raise mijia_error("连接米家服务失败，请检查网络后重试")
        if isinstance(exc, (ValueError, TypeError, KeyError, IndexError, AttributeError)):
            raise mijia_error("米家返回的数据格式异常，请稍后重试")
        raise mijia_error("米家服务暂时不可用，请稍后重试")

    def get_snapshot(self, refresh: bool = False) -> dict[str, Any]:
        with self._lock:
            mode = self._mode
            if mode == "demo":
                return self._demo.snapshot()
            if mode != "real":
                raise no_active_session()
            api = self._api
            if api is None or not self._authenticated:
                raise auth_required()
            now = self._clock()
            cached = self._snapshot_cache
            cache_fresh = bool(cached and 0 <= now - cached["at"] < float(self.settings.snapshot_ttl))
            if cache_fresh and not refresh:
                # 缓存不能短路认证失效检查：缓存命中时也确认凭据仍可用
                if self._available(api):
                    return cached["snapshot"]
                self._mark_auth_lost_locked()
                raise auth_required()
            return self._refresh_real_snapshot_locked()

    def _refresh_real_snapshot_locked(self) -> dict[str, Any]:
        api = self._api
        if api is None:
            raise auth_required()
        try:
            snapshot = self._build_real_snapshot_locked(api)
        except Exception as exc:
            self._raise_api_exception_locked(exc)
        self._snapshot_cache = {"at": self._clock(), "snapshot": snapshot}
        return snapshot

    def _build_real_snapshot_locked(self, api: Any) -> dict[str, Any]:
        notices: list[str] = []
        homes_raw = api.get_homes_list()
        own_raw = api.get_devices_list()
        if not isinstance(homes_raw, list) or not isinstance(own_raw, list):
            raise ValueError("unexpected homes/devices payload")
        homes_raw = [item for item in homes_raw if isinstance(item, dict)]
        total_device_entries = len(own_raw)
        own_raw = [item for item in own_raw if isinstance(item, dict)]
        skipped_device_entries = (total_device_entries - len(own_raw)) + sum(1 for item in own_raw if item.get("did") is None)

        # 共享设备 / 场景是加分项：失败只降级为 notices，不拖垮整个快照
        try:
            shared_raw = api.get_shared_devices_list()
            if not isinstance(shared_raw, list):
                raise ValueError("unexpected shared devices payload")
            total_shared = len(shared_raw)
            shared_raw = [item for item in shared_raw if isinstance(item, dict)]
            skipped_device_entries += total_shared - len(shared_raw) + sum(1 for item in shared_raw if item.get("did") is None)
        except Exception as exc:
            if self._is_auth_exception(exc):
                raise
            shared_raw = []
            notices.append("共享设备列表暂时无法获取，请稍后刷新重试")
            logger.info("共享设备获取失败: %s", type(exc).__name__)
        try:
            scenes_raw = api.get_scenes_list()
            if not isinstance(scenes_raw, list):
                raise ValueError("unexpected scenes payload")
            scenes_raw = [item for item in scenes_raw if isinstance(item, dict)]
        except Exception as exc:
            if self._is_auth_exception(exc):
                raise
            scenes_raw = []
            notices.append("场景列表暂时无法获取，请稍后刷新重试")
            logger.info("场景列表获取失败: %s", type(exc).__name__)

        home_names = {str(home.get("id", "")): str(home.get("name") or "未命名家庭") for home in homes_raw}
        room_index = build_room_index(homes_raw)

        # (raw, did, homeId, homeName, roomId, roomName, shared, online)
        rows: list[dict[str, Any]] = []
        seen_dids: set[str] = set()

        def add_row(raw: dict[str, Any], *, shared: bool) -> None:
            did_value = raw.get("did")
            if did_value is None:
                return
            did = str(did_value)
            if not did or did in seen_dids:
                return
            seen_dids.add(did)
            if shared:
                rows.append({
                    "raw": raw, "id": did, "homeId": "shared", "homeName": "共享设备",
                    "roomId": "shared:unassigned", "roomName": "未分配", "shared": True,
                    "online": _as_bool(raw.get("isOnline", raw.get("is_online", False))),
                })
                return
            location = room_index.get(did)
            home_id = str(raw.get("home_id") or "")
            if location:
                home_id = home_id or location["homeId"]
                room_id = location["roomId"]
                room_name = location["roomName"]
            else:
                room_id = f"{home_id or 'unknown'}:unassigned"
                room_name = "未分配"
            rows.append({
                "raw": raw, "id": did, "homeId": home_id,
                "homeName": home_names.get(home_id, "未知家庭"),
                "roomId": room_id, "roomName": room_name, "shared": False,
                "online": _as_bool(raw.get("isOnline", raw.get("is_online", False))),
            })

        for raw in own_raw:
            add_row(raw, shared=False)
        for raw in shared_raw:
            add_row(raw, shared=True)
        if skipped_device_entries > 0:
            notices.append(f"有 {skipped_device_entries} 条设备数据格式异常，已跳过")

        # 规格：按 spec_type 去重批量取（带缓存 / 超时 / 并发上限），失败的降级
        spec_types: list[str] = []
        seen_spec_types: set[str] = set()
        for row in rows:
            spec_type = str(row["raw"].get("spec_type") or "").strip()
            if spec_type and spec_type not in seen_spec_types:
                seen_spec_types.add(spec_type)
                spec_types.append(spec_type)
        raw_specs: dict[str, Any] = {}
        if spec_types:
            try:
                fetched = self._specs.get_many(spec_types)
            except Exception as exc:
                logger.info("规格客户端异常: %s", type(exc).__name__)
                fetched = {}
            if isinstance(fetched, dict):
                raw_specs = fetched
        parsed_by_type: dict[str, ParsedSpec] = {}
        for spec_type in spec_types:
            data = raw_specs.get(spec_type) if isinstance(raw_specs, dict) else None
            if not isinstance(data, dict):
                continue
            try:
                parsed_by_type[spec_type] = parse_spec(data)
            except Exception as exc:
                logger.info("规格解析失败: %s", type(exc).__name__)

        # 规范化设备（state 稍后回填）
        devices: list[dict[str, Any]] = []
        spec_by_did: dict[str, ParsedSpec] = {}
        missing_spec_count = 0
        unavailable_spec_count = 0
        for row in rows:
            raw = row["raw"]
            did = row["id"]
            spec_type = str(raw.get("spec_type") or "").strip()
            parsed = parsed_by_type.get(spec_type) if spec_type else None
            if parsed is None:
                if spec_type:
                    unavailable_spec_count += 1
                else:
                    missing_spec_count += 1
            else:
                spec_by_did[did] = parsed
            record: dict[str, Any] = {
                "id": did,
                "name": localize_device_name(raw.get("name") or raw.get("model") or did, raw.get("model")),
                "model": str(raw.get("model") or ""),
                "category": category_for_device(raw.get("spec_type"), raw.get("model")),
                "homeId": row["homeId"],
                "homeName": row["homeName"],
                "roomId": row["roomId"],
                "roomName": row["roomName"],
                "online": bool(row["online"]),
                "capabilities": [dict(cap) for cap in parsed.capabilities] if parsed is not None else [],
                "state": {},
            }
            if row["shared"]:
                record["shared"] = True
            # capabilities 里含 options/range 等嵌套结构，做一次深拷贝避免多设备共享同一对象
            if parsed is not None:
                record["capabilities"] = json.loads(json.dumps(parsed.capabilities, ensure_ascii=False))
            devices.append(record)
        if missing_spec_count:
            notices.append(f"有 {missing_spec_count} 台设备缺少规格信息，暂时无法控制")
        if unavailable_spec_count:
            notices.append(f"有 {unavailable_spec_count} 台设备的规格暂时无法获取，相关控制项暂不可用")

        # 批量读取在线设备的属性：每批 ≤50，按 (did, siid, piid) 回填；单条失败不影响其它字段
        queries: list[dict[str, Any]] = []
        for record in devices:
            if not record["online"]:
                continue
            parsed = spec_by_did.get(record["id"])
            if parsed is None:
                continue
            for read_prop in parsed.read_props:
                queries.append({
                    "did": record["id"],
                    "siid": read_prop.binding.siid,
                    "piid": read_prop.binding.piid,
                })
        values: dict[tuple[str, int, int], Any] = {}
        failed_batches = 0
        batch_size = max(1, int(self.settings.prop_batch_size))
        for start in range(0, len(queries), batch_size):
            batch = queries[start:start + batch_size]
            try:
                result = api.get_devices_prop(batch)
            except Exception as exc:
                if self._is_auth_exception(exc):
                    raise
                failed_batches += 1
                logger.info("设备属性批量读取失败: %s", type(exc).__name__)
                continue
            if isinstance(result, dict):
                result_items = [result]
            elif isinstance(result, list):
                result_items = result
            else:
                result_items = []
            for item in result_items:
                if not isinstance(item, dict):
                    continue
                code = item.get("code", 0)
                if isinstance(code, bool):
                    continue
                try:
                    code_int = int(code) if code is not None else 0
                except (TypeError, ValueError):
                    code_int = 0
                if code_int != 0:
                    continue  # 单条失败（离线/不支持等）直接跳过
                did = item.get("did")
                siid = _safe_int(item.get("siid"))
                piid = _safe_int(item.get("piid"))
                if did is None or siid is None or piid is None or "value" not in item:
                    continue
                values[(str(did), siid, piid)] = item.get("value")
        if failed_batches:
            notices.append(f"有 {failed_batches} 批设备状态读取失败，已显示可用数据")

        for record in devices:
            if not record["online"]:
                continue
            parsed = spec_by_did.get(record["id"])
            if parsed is None:
                continue
            record["state"] = apply_prop_values(parsed, record["id"], values)

        homes = build_homes(homes_raw, devices)
        scenes = build_scenes(scenes_raw, homes_raw)
        snapshot: dict[str, Any] = {
            "mode": "real",
            "generatedAt": utc_now_iso(),
            "homes": homes,
            "devices": devices,
            "scenes": scenes,
            "energy": build_real_energy(),
            "summary": {
                "deviceCount": len(devices),
                "onlineCount": sum(1 for device in devices if device["online"]),
                "roomCount": sum(home["roomCount"] for home in homes),
                "sceneCount": len(scenes),
            },
            "notices": notices,
        }
        self._device_specs = spec_by_did
        return snapshot

    # ------------------------------------------------------------------
    # 设备洞察：用电 / 温湿度历史
    # ------------------------------------------------------------------
    def get_device_insight(self, device_id: str) -> dict[str, Any]:
        """返回单台设备的用电 / 温湿度历史；真实模式尽力调用米家统计接口并诚实降级。"""
        with self._lock:
            if self._mode == "demo":
                return self._demo.device_insight(device_id)
            if self._mode != "real":
                raise no_active_session()
            api = self._api
            if api is None or not self._authenticated:
                raise auth_required()
            device = self._find_cached_device_locked(device_id)
            if device is None:
                self._refresh_real_snapshot_locked()
                device = self._find_cached_device_locked(device_id)
                if device is None:
                    raise device_not_found()
            parsed = self._device_specs.get(device_id)
            try:
                return self._build_real_device_insight_locked(api, device, parsed)
            except Exception as exc:
                if self._is_auth_exception(exc):
                    self._raise_api_exception_locked(exc)
                logger.info("设备洞察获取失败: %s", type(exc).__name__)
                return self._unavailable_insight(device, "米家统计服务暂时不可用，稍后再试。")

    def _unavailable_insight(self, device: dict[str, Any], message: str) -> dict[str, Any]:
        state = device.get("state") or {}
        return {
            "deviceId": device["id"],
            "generatedAt": utc_now_iso(),
            "source": "unavailable",
            "energy": {
                "available": False,
                "currentPowerW": _number_or_none(state.get("powerW")),
                "todayKwh": None, "weekKwh": None,
                "totalKwh": _number_or_none(state.get("energyKwh")),
                "unit": "kWh", "daily": [], "message": message,
            },
            "temperature": None, "humidity": None, "message": message,
        }

    def _safe_statistics_locked(self, api: Any, device_id: str, key: str, data_type: str, limit: int, start: float, end: float) -> list[dict[str, Any]]:
        if not hasattr(api, "get_statistics"):
            return []
        try:
            raw = api.get_statistics({
                "did": device_id,
                "key": key,
                "data_type": data_type,
                "limit": limit,
                "time_start": int(start),
                "time_end": int(end),
            })
        except Exception as exc:
            if self._is_auth_exception(exc):
                raise
            logger.info("设备统计接口失败: %s", type(exc).__name__)
            return []
        return parse_statistics_entries(raw)

    def _build_real_device_insight_locked(self, api: Any, device: dict[str, Any], parsed: ParsedSpec | None) -> dict[str, Any]:
        state = device.get("state") or {}
        readouts: dict[str, Any] = {}
        if parsed is not None:
            for read_prop in parsed.read_props:
                if read_prop.is_readout and read_prop.state_key not in readouts:
                    readouts[read_prop.state_key] = read_prop.binding
        now = time.time()
        model = str(device.get("model") or "").lower()
        profile = ENERGY_STAT_PROFILES.get(model)
        energy: dict[str, Any] = {
            "available": False,
            "currentPowerW": _number_or_none(state.get("powerW")),
            "todayKwh": None, "weekKwh": None,
            # 不再把 power-consumption 的原始读数当 kWh。累计口径未核对的型号留空。
            "totalKwh": None,
            "unit": "kWh", "daily": [], "message": None,
        }
        if profile is not None:
            entries = self._safe_statistics_locked(api, device["id"], profile.key, profile.data_type, 7, now - 7 * 86400, now)
            by_day: dict[str, float] = {}
            for item in entries:
                ts = item["time"]
                if item["value"] < 0:
                    continue
                day = time.strftime("%Y-%m-%d", time.localtime(ts))
                # 原始统计值乘以官方倍率（cuco.plug.v3 为 0.01）。
                by_day[day] = by_day.get(day, 0.0) + float(item["value"]) * profile.scale
            daily = [
                {"label": WEEKDAY_CN[time.strptime(day, "%Y-%m-%d").tm_wday], "date": day, "kwh": round(kwh, 3)}
                for day, kwh in sorted(by_day.items())
            ][-7:]
            if daily:
                energy.update({
                    "available": True,
                    "daily": daily,
                    "todayKwh": daily[-1]["kwh"],
                    "weekKwh": round(sum(item["kwh"] for item in daily), 3),
                })
        if not energy["available"]:
            metered_category = device.get("category") in {"outlet", "switch"}
            if profile is not None:
                energy["message"] = (
                    "这台设备暂时没有可读取的云端用电统计；当前功率来自设备实时读数。"
                    if energy["currentPowerW"] is not None
                    else "这台设备暂时没有可读取的云端用电统计。"
                )
            elif metered_category:
                energy["message"] = (
                    "该型号的用电统计口径尚未核对，暂不展示历史用电量，避免把原始数字误当成度数。"
                    + ("当前功率仍来自设备实时读数。" if energy["currentPowerW"] is not None else "")
                )
            else:
                energy["message"] = "这台设备没有可读取的用电记录。"

        climate: dict[str, Any] = {}
        for key, unit, data_type, limit, decimals in (
            ("temperature", "°C", "stat_hour_v3", 24, 1),
            ("humidity", "%", "stat_hour_v3", 24, 0),
        ):
            if key not in readouts:
                continue
            current = _number_or_none(state.get(key))
            read_prop = readouts[key]
            entries = self._safe_statistics_locked(api, device["id"], f"{read_prop.siid}.{read_prop.piid}", data_type, limit, now - 24 * 3600, now)
            points = [
                {"label": time.strftime("%H:%M", time.localtime(item["time"])), "value": round(item["value"], decimals)}
                for item in entries
                if key != "humidity" or item["value"] >= 0
            ]
            if points:
                values = [float(point["value"]) for point in points]
                current = values[-1] if current is None else current
                climate[key] = {
                    "available": True,
                    "current": current,
                    "unit": unit,
                    "average": round(sum(values) / len(values), decimals),
                    "minimum": min(values),
                    "maximum": max(values),
                    "points": points,
                    "message": None,
                }
            else:
                climate[key] = {
                    "available": False,
                    "current": current,
                    "unit": unit,
                    "average": None, "minimum": None, "maximum": None,
                    "points": [],
                    "message": "这台设备目前只上报实时读数，米家统计接口没有返回历史数据。",
                }
        return {
            "deviceId": device["id"],
            "generatedAt": utc_now_iso(),
            "source": "mijia",
            "energy": energy,
            "temperature": climate.get("temperature"),
            "humidity": climate.get("humidity"),
            "message": None,
        }

    # ------------------------------------------------------------------
    # 控制
    # ------------------------------------------------------------------
    def control(self, device_id: str, capability: str, value: Any) -> dict[str, Any]:
        with self._lock:
            if self._mode == "demo":
                device, message = self._demo.control(device_id, capability, value)
                return {"device": device, "message": message}
            if self._mode != "real":
                raise no_active_session()
            api = self._api
            if api is None:
                raise auth_required()
            device = self._find_cached_device_locked(device_id)
            if device is None:
                self._refresh_real_snapshot_locked()
                device = self._find_cached_device_locked(device_id)
                if device is None:
                    raise device_not_found()
            cap = next((item for item in device.get("capabilities", []) if item.get("key") == capability), None)
            if cap is None:
                raise capability_unsupported(f"「{device.get('name', '这台设备')}」不支持调节「{capability}」")
            if not cap.get("writable", False):
                raise capability_unsupported(f"「{device.get('name', '这台设备')}」的「{cap.get('label') or capability}」不支持控制")
            normalized = validate_capability_value(cap, value)
            if not device.get("online", False):
                raise device_offline(str(device.get("name") or device_id))
            parsed = self._device_specs.get(device_id)
            binding = parsed.control_props.get(capability) if parsed is not None else None
            if binding is None:
                raise capability_unsupported(f"「{device.get('name', '这台设备')}」暂不支持控制「{cap.get('label') or capability}」")
            raw_value = raw_value_for_write(cap, binding, normalized)
            try:
                result = api.set_devices_prop({
                    "did": device_id,
                    "siid": binding.siid,
                    "piid": binding.piid,
                    "value": raw_value,
                })
            except Exception as exc:
                self._raise_api_exception_locked(exc)
            item = result[0] if isinstance(result, list) and result else result
            code = None
            message_text = ""
            if isinstance(item, dict):
                raw_code = item.get("code")
                if not isinstance(raw_code, bool):
                    try:
                        code = int(raw_code) if raw_code is not None else None
                    except (TypeError, ValueError):
                        code = None
                message_text = str(item.get("message") or "")
            if code not in (0, 1):
                if not message_text or message_text == "未知错误":
                    message_text = "设备没有响应，请稍后重试"
                raise mijia_error(f"控制失败：{message_text}")
            device["state"][capability] = normalized
            return {"device": device, "message": describe_value_change(cap, normalized)}

    def _find_cached_device_locked(self, device_id: str) -> dict[str, Any] | None:
        cached = self._snapshot_cache
        if not cached:
            return None
        for device in cached["snapshot"].get("devices", []):
            if device.get("id") == device_id:
                return device
        return None

    # ------------------------------------------------------------------
    # 场景
    # ------------------------------------------------------------------
    def run_scene(self, scene_id: str) -> dict[str, Any]:
        with self._lock:
            if self._mode == "demo":
                message = self._demo.run_scene(scene_id)
                return {"ok": True, "message": message}
            if self._mode != "real":
                raise no_active_session()
            api = self._api
            if api is None:
                raise auth_required()
            scene = self._find_scene_locked(scene_id)
            if scene is None:
                raise scene_not_found()
            home_id = str(scene.get("homeId") or "")
            try:
                result = api.run_scene(scene_id, home_id)
            except Exception as exc:
                self._raise_api_exception_locked(exc)
            if not result:
                raise scene_failed()
            # 场景执行后设备状态未知：清掉快照，下次读取最新状态
            self._snapshot_cache = None
            self._device_specs = {}
            return {"ok": True, "message": "场景已执行"}

    def _find_scene_locked(self, scene_id: str) -> dict[str, Any] | None:
        cached = self._snapshot_cache
        if cached:
            for scene in cached["snapshot"].get("scenes", []):
                if scene.get("id") == scene_id:
                    return scene
        api = self._api
        if api is None:
            raise auth_required()
        try:
            scenes_raw = api.get_scenes_list()
        except Exception as exc:
            self._raise_api_exception_locked(exc)
        if isinstance(scenes_raw, list):
            for scene in scenes_raw:
                if not isinstance(scene, dict):
                    continue
                raw_id = scene.get("scene_id", scene.get("id"))
                if raw_id is not None and str(raw_id) == scene_id:
                    return {"id": scene_id, "homeId": str(scene.get("home_id") or "")}
        return None

    # ------------------------------------------------------------------
    # QR 登录
    # ------------------------------------------------------------------
    def qr_start(self) -> dict[str, Any]:
        with self._lock:
            if self._closed:
                raise qr_failed("服务正在关闭，请稍后重试")
            now = self._clock()
            self._expire_qr_locked(now)
            current = self._qr_sessions.get(self._qr_current_id) if self._qr_current_id else None
            if current is not None and current.status == "waiting":
                return self._qr_payload_locked(current, now)
            api = self._ensure_api_locked()
            try:
                login_data = api._get_qr_login_data()
            except Exception as exc:
                logger.warning("获取 QR 登录数据失败: %s", type(exc).__name__)
                raise qr_failed() from None
            if not isinstance(login_data, dict):
                raise qr_failed()
            if login_data.get("refreshed"):
                self._mark_authenticated_locked(api)
                return {
                    "sessionId": None,
                    "status": "authenticated",
                    "qrSvg": None,
                    "message": "已使用已保存的登录状态",
                    "expiresInSeconds": 0,
                }
            login_url = login_data.get("loginUrl")
            if not isinstance(login_url, str) or not login_url:
                logger.warning("QR 登录数据缺少 loginUrl")
                raise qr_failed()
            try:
                svg = render_qr_svg(login_url)
            except Exception as exc:
                logger.warning("生成 QR SVG 失败: %s", type(exc).__name__)
                raise qr_failed("生成登录二维码失败，请稍后重试") from None
            session_id = uuid.uuid4().hex
            session = QrSession(
                id=session_id,
                created_at=now,
                expires_at=now + float(self.settings.qr_ttl),
                qr_svg=svg,
                login_data=login_data,
            )
            self._qr_sessions[session_id] = session
            self._qr_current_id = session_id
            self._prune_qr_locked(now)
            auth_data = getattr(api, "auth_data", None)
            initial_auth = dict(auth_data) if isinstance(auth_data, dict) else {}
            thread = threading.Thread(
                target=self._qr_worker,
                args=(session_id, login_data, initial_auth),
                daemon=True,
                name=f"qr-login-{session_id[:8]}",
            )
            thread.start()
            return self._qr_payload_locked(session, now)

    def qr_poll(self, session_id: str) -> dict[str, Any]:
        with self._lock:
            now = self._clock()
            self._expire_qr_locked(now)
            session = self._qr_sessions.get(session_id)
            if session is None:
                raise qr_session_not_found()
            return {"status": session.status, "message": session.message}

    def _ensure_api_locked(self) -> Any:
        if self._api is None:
            try:
                self._api = self._api_factory(self._auth_path)
            except Exception as exc:
                logger.warning("初始化米家会话失败: %s", type(exc).__name__)
                raise qr_failed("读取登录状态失败，请稍后重试") from None
            if self._account is None:
                self._account = account_from_auth(getattr(self._api, "auth_data", None))
        return self._api

    def _qr_payload_locked(self, session: QrSession, now: float) -> dict[str, Any]:
        if session.status == "waiting":
            remaining = max(0, int(math.ceil(session.expires_at - now)))
            return {
                "sessionId": session.id,
                "status": "waiting",
                "qrSvg": session.qr_svg,
                "message": session.message,
                "expiresInSeconds": remaining,
            }
        return {
            "sessionId": session.id,
            "status": session.status,
            "qrSvg": None,
            "message": session.message,
            "expiresInSeconds": 0,
        }

    def _expire_qr_locked(self, now: float) -> None:
        for session in self._qr_sessions.values():
            if session.status == "waiting" and now >= session.expires_at:
                session.status = "expired"
                session.message = QR_EXPIRED_MESSAGE
                session.qr_svg = None
                session.login_data = None

    def _cancel_waiting_qr_locked(self, message: str) -> None:
        cancelled = False
        for session in self._qr_sessions.values():
            if session.status == "waiting":
                session.status = "failed"
                session.message = message
                session.qr_svg = None
                session.login_data = None
                cancelled = True
        if cancelled:
            self._qr_current_id = None

    def _prune_qr_locked(self, now: float) -> None:
        stale = [
            session_id for session_id, session in self._qr_sessions.items()
            if session.status != "waiting" and now - session.expires_at > 3600
        ]
        for session_id in stale:
            self._qr_sessions.pop(session_id, None)

    def _qr_worker(self, session_id: str, login_data: dict[str, Any], initial_auth: dict[str, Any]) -> None:
        """后台 daemon 线程：staging api 长轮询；成功/失败都在锁内做“是否仍是当前会话”的校验。"""
        staging_dir = self._staging_root / session_id
        staging_auth_path = staging_dir / "auth.json"
        try:
            try:
                staging_dir.mkdir(parents=True, exist_ok=True)
                staging_api = self._api_factory(staging_auth_path)
                staging_auth_data = getattr(staging_api, "auth_data", None)
                if initial_auth and isinstance(staging_auth_data, dict):
                    staging_api.auth_data = dict(initial_auth)
                staging_api._complete_qr_login(login_data)
            except Exception as exc:
                self._qr_fail(session_id, exc)
                return
            self._qr_complete(session_id, staging_auth_path)
        except Exception as exc:  # 线程的最后一道保护：不把异常抛给解释器
            logger.warning("QR 登录线程异常: %s", type(exc).__name__)
            try:
                self._qr_fail(session_id, exc)
            except Exception:
                pass
        finally:
            shutil.rmtree(staging_dir, ignore_errors=True)

    def _qr_fail(self, session_id: str, exc: BaseException) -> None:
        with self._lock:
            now = self._clock()
            self._expire_qr_locked(now)
            session = self._qr_sessions.get(session_id)
            if session is None or session.status != "waiting" or self._qr_current_id != session_id:
                return
            text = ""
            try:
                text = str(exc)
            except Exception:
                text = ""
            if "超时" in text or isinstance(exc, requests.Timeout):
                session.message = "登录超时，请重新获取二维码"
            else:
                session.message = "登录失败，请重新获取二维码后再试"
            session.status = "failed"
            session.qr_svg = None
            session.login_data = None
            logger.warning("QR 登录失败: %s", type(exc).__name__)

    def _fail_qr_session_locked(self, session: QrSession, message: str) -> None:
        session.status = "failed"
        session.message = message
        session.qr_svg = None
        session.login_data = None

    def _qr_complete(self, session_id: str, staging_auth_path: Path) -> None:
        with self._lock:
            now = self._clock()
            self._expire_qr_locked(now)
            session = self._qr_sessions.get(session_id)
            if (
                session is None
                or session.status != "waiting"
                or self._qr_current_id != session_id
                or self._closed
                or now >= session.expires_at
            ):
                logger.info("QR 登录在非活动会话上完成，已忽略")
                return
            try:
                raw_text = staging_auth_path.read_text(encoding="utf-8")
                data = json.loads(raw_text)
                if not isinstance(data, dict) or not REQUIRED_AUTH_KEYS.issubset(set(data.keys())):
                    raise ValueError("incomplete auth data")
            except Exception:
                self._fail_qr_session_locked(session, "登录返回的数据不完整，请重新获取二维码")
                logger.warning("QR 登录返回的认证数据不完整")
                return
            try:
                # staging 与 auth.json 同在 data-dir，os.replace 是原子替换
                os.replace(staging_auth_path, self._auth_path)
            except OSError as exc:
                self._fail_qr_session_locked(session, "保存登录状态失败，请稍后重试")
                logger.warning("保存 QR 认证数据失败: %s", type(exc).__name__)
                return
            try:
                new_api = self._api_factory(self._auth_path)
            except Exception as exc:
                self._fail_qr_session_locked(session, "登录状态加载失败，请重新登录")
                logger.warning("加载新认证数据失败: %s", type(exc).__name__)
                return
            self._api = new_api
            self._account = account_from_auth(getattr(new_api, "auth_data", None))
            self._authenticated = True
            self._mode = "real"
            self._snapshot_cache = None
            self._device_specs = {}
            self._epoch += 1
            session.status = "authenticated"
            session.message = QR_SUCCESS_MESSAGE
            session.qr_svg = None
            session.login_data = None
            self._qr_current_id = None

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    def shutdown(self) -> None:
        with self._lock:
            self._closed = True
            self._cancel_waiting_qr_locked("服务正在关闭，请重新获取二维码")
            self._snapshot_cache = None

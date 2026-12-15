"""全局常量与运行配置（版本、路径、超时等）。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "mijia-glass-pc"
# Electron passes its packaged version in MIJIA_GLASS_VERSION, so package.json stays the single source of truth.
VERSION = (os.environ.get("MIJIA_GLASS_VERSION") or "1.0.0").strip() or "1.0.0"
DEFAULT_PORT = 8765
HOST = "127.0.0.1"

# 契约固定的行为参数
QR_TTL_SECONDS = 120.0          # 二维码 120 秒过期
SNAPSHOT_TTL_SECONDS = 15.0     # 真实快照默认缓存 15 秒
PROP_BATCH_SIZE = 50            # get_devices_prop 每批最多 50 条
AVAILABLE_PROBE_TIMEOUT_SECONDS = 6.0  # 启动时探测 available 的最长等待

# 米家规格缓存（miot-spec.org 公共接口）
SPEC_URL = "https://miot-spec.org/miot-spec-v2/instance"
SPEC_CACHE_TTL_SECONDS = 24 * 60 * 60.0   # 原始结果至少缓存 24 小时
SPEC_FETCH_TIMEOUT_SECONDS = 8.0          # 单次请求超时（≤8s）
SPEC_FETCH_CONCURRENCY = 4                # 并发抓取上限
SPEC_NEGATIVE_TTL_SECONDS = 60.0          # 抓取失败后的短暂冷却，避免反复卡住快照


def default_data_dir() -> Path:
    """未显式传 --data-dir 时的默认目录（Electron 始终显式传入）。"""
    env_dir = os.environ.get("MIJIA_GLASS_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
        return Path(base) / APP_NAME
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / APP_NAME
    return Path.home() / ".local" / "share" / APP_NAME


@dataclass
class Settings:
    """一次服务进程的配置；所有持久化文件都落在 data_dir 内。"""

    data_dir: Path
    port: int = DEFAULT_PORT
    demo: bool = False
    version: str = VERSION
    snapshot_ttl: float = SNAPSHOT_TTL_SECONDS
    qr_ttl: float = QR_TTL_SECONDS
    spec_ttl: float = SPEC_CACHE_TTL_SECONDS
    spec_fetch_timeout: float = SPEC_FETCH_TIMEOUT_SECONDS
    spec_fetch_concurrency: int = SPEC_FETCH_CONCURRENCY
    prop_batch_size: int = PROP_BATCH_SIZE
    available_probe_timeout: float = AVAILABLE_PROBE_TIMEOUT_SECONDS

    def ensure_data_dir(self) -> Path:
        path = Path(self.data_dir).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        return path

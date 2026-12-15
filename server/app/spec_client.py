"""miot-spec.org 规格抓取 + data-dir 缓存（超时 ≤8s、限量并发、至少缓存 24h）。"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable

import requests

from .config import (
    SPEC_CACHE_TTL_SECONDS,
    SPEC_FETCH_CONCURRENCY,
    SPEC_FETCH_TIMEOUT_SECONDS,
    SPEC_NEGATIVE_TTL_SECONDS,
    SPEC_URL,
)

logger = logging.getLogger("mijia_glass.spec")
FETCH_HEADERS = {"User-Agent": "mijia-glass-pc/1.0 (+local desktop app)"}


def _safe_file_stem(spec_type: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", spec_type)[:96].strip("_") or "spec"
    digest = hashlib.sha1(spec_type.encode("utf-8")).hexdigest()[:12]
    return f"{slug}-{digest}"


class SpecClient:
    """按 spec_type 缓存原始 miot-spec-v2 instance JSON。

    缓存文件：<data-dir>/spec-cache/<safe-stem>.json  {"spec_type","fetchedAt","data"}。
    抓取失败不写缓存，只做一个短暂的负缓存（默认 60s），避免每次快照都等待超时。
    """

    def __init__(
        self,
        data_dir: str | Path,
        *,
        http_get: Callable[..., Any] | None = None,
        ttl_seconds: float = SPEC_CACHE_TTL_SECONDS,
        timeout: float = SPEC_FETCH_TIMEOUT_SECONDS,
        max_workers: int = SPEC_FETCH_CONCURRENCY,
        clock: Callable[[], float] | None = None,
        url: str = SPEC_URL,
        negative_ttl_seconds: float = SPEC_NEGATIVE_TTL_SECONDS,
    ) -> None:
        self.cache_dir = Path(data_dir) / "spec-cache"
        self._http_get = http_get or requests.get
        self._ttl = float(ttl_seconds)
        self._timeout = min(float(timeout), 8.0)  # 契约：请求超时 ≤8s
        self._max_workers = max(1, int(max_workers))
        self._clock = clock or time.time
        self._url = url
        self._negative_ttl = float(negative_ttl_seconds)
        self._failed_until: dict[str, float] = {}
        self._lock = threading.Lock()

    # ---- 缓存文件 ----
    def _cache_path(self, spec_type: str) -> Path:
        return self.cache_dir / f"{_safe_file_stem(spec_type)}.json"

    def _read_cache(self, spec_type: str, now: float) -> dict[str, Any] | None:
        path = self._cache_path(spec_type)
        try:
            if not path.is_file():
                return None
            wrapper = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(wrapper, dict):
            return None
        fetched_at = wrapper.get("fetchedAt")
        data = wrapper.get("data")
        if isinstance(fetched_at, bool) or not isinstance(fetched_at, (int, float)):
            return None
        if not isinstance(data, dict) or not isinstance(data.get("services"), list):
            return None
        age = now - float(fetched_at)
        if age >= self._ttl:
            return None
        return data

    def _write_cache(self, spec_type: str, payload: dict[str, Any], fetched_at: float) -> None:
        tmp: Path | None = None
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path = self._cache_path(spec_type)
            tmp = path.with_name(path.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
            wrapper = {"spec_type": spec_type, "fetchedAt": fetched_at, "data": payload}
            tmp.write_text(json.dumps(wrapper, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)
        except OSError as exc:
            logger.info("写入规格缓存失败: %s", type(exc).__name__)
            if tmp is not None:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass

    # ---- 抓取 ----
    def _fetch_and_cache(self, spec_type: str) -> dict[str, Any] | None:
        try:
            response = self._http_get(
                self._url,
                params={"type": spec_type},
                timeout=self._timeout,
                headers=dict(FETCH_HEADERS),
            )
        except Exception as exc:  # requests 异常文本可能带 URL，只记录类型
            logger.info("规格请求失败: %s", type(exc).__name__)
            return None
        if getattr(response, "status_code", None) != 200:
            return None
        try:
            payload = response.json()
        except Exception as exc:
            logger.info("规格响应不是合法 JSON: %s", type(exc).__name__)
            return None
        if not isinstance(payload, dict) or not isinstance(payload.get("services"), list):
            return None
        self._write_cache(spec_type, payload, self._clock())
        return payload

    def get_many(self, spec_types: list[str] | tuple[str, ...]) -> dict[str, dict[str, Any] | None]:
        """返回 {spec_type: 原始 spec | None}；None 表示暂时获取失败。并发抓取受限。"""
        unique: list[str] = []
        seen: set[str] = set()
        for raw in spec_types or []:
            spec_type = str(raw or "").strip()
            if not spec_type or spec_type in seen:
                continue
            seen.add(spec_type)
            unique.append(spec_type)

        results: dict[str, dict[str, Any] | None] = {}
        misses: list[str] = []
        now = self._clock()
        for spec_type in unique:
            cached = self._read_cache(spec_type, now)
            if cached is not None:
                results[spec_type] = cached
                continue
            if self._failed_until.get(spec_type, 0.0) > now:
                results[spec_type] = None
                continue
            misses.append(spec_type)

        if misses:
            workers = max(1, min(self._max_workers, len(misses)))
            with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="miot-spec") as pool:
                futures = {pool.submit(self._fetch_and_cache, spec_type): spec_type for spec_type in misses}
                for future in as_completed(futures):
                    spec_type = futures[future]
                    try:
                        payload = future.result()
                    except Exception as exc:
                        logger.info("规格抓取线程异常: %s", type(exc).__name__)
                        payload = None
                    results[spec_type] = payload
                    if payload is None:
                        self._failed_until[spec_type] = now + self._negative_ttl
                    else:
                        self._failed_until.pop(spec_type, None)

        return {spec_type: results.get(spec_type) for spec_type in unique}

    def get(self, spec_type: str) -> dict[str, Any] | None:
        return self.get_many([spec_type]).get(str(spec_type).strip())

    def clear_failures(self) -> None:
        with self._lock:
            self._failed_until.clear()

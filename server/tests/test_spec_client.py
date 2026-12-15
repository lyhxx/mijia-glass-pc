"""SpecClient 测试：超时、缓存文件、TTL、失败负缓存、并发上限、非法响应。"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import pytest
import requests

from app.spec_client import SpecClient
from tests.helpers import FakeClock, SPEC_LIGHT, light_spec


class FakeResponse:
    def __init__(self, payload=None, status_code: int = 200, json_error: BaseException | None = None):
        self.payload = payload
        self.status_code = status_code
        self.json_error = json_error

    def json(self):
        if self.json_error is not None:
            raise self.json_error
        return self.payload


class FakeHttp:
    def __init__(self, payload_factory=None, *, status_code: int = 200, raises=None, delay: float = 0.0, json_error=None):
        self.payload_factory = payload_factory or (lambda spec_type: light_spec())
        self.status_code = status_code
        self.raises = raises
        self.delay = delay
        self.json_error = json_error
        self.calls: list[dict] = []
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()

    def __call__(self, url, params=None, timeout=None, headers=None):
        with self._lock:
            self.calls.append({"url": url, "params": dict(params or {}), "timeout": timeout, "headers": dict(headers or {})})
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            if self.delay:
                time.sleep(self.delay)
            if self.raises is not None:
                raise self.raises
            payload = self.payload_factory((params or {}).get("type"))
            return FakeResponse(payload, self.status_code, self.json_error)
        finally:
            with self._lock:
                self.active -= 1


def cache_files(tmp_path: Path) -> list[Path]:
    cache_dir = tmp_path / "spec-cache"
    return sorted(cache_dir.glob("*.json")) if cache_dir.exists() else []


def test_fetches_with_timeout_and_caches_raw_payload(tmp_path):
    http = FakeHttp()
    clock = FakeClock(1000.0)
    client = SpecClient(tmp_path, http_get=http, clock=clock, ttl_seconds=86400.0, timeout=8.0, max_workers=4)
    result = client.get_many([SPEC_LIGHT, SPEC_LIGHT, ""])
    assert list(result) == [SPEC_LIGHT]
    assert result[SPEC_LIGHT] == light_spec()
    assert len(http.calls) == 1
    call = http.calls[0]
    assert call["url"] == "https://miot-spec.org/miot-spec-v2/instance"
    assert call["params"] == {"type": SPEC_LIGHT}
    assert call["timeout"] == 8.0
    assert call["headers"].get("User-Agent")

    # 原始结果写进了 data-dir/spec-cache
    files = cache_files(tmp_path)
    assert len(files) == 1
    wrapper = json.loads(files[0].read_text(encoding="utf-8"))
    assert wrapper["spec_type"] == SPEC_LIGHT
    assert wrapper["fetchedAt"] == 1000.0
    assert wrapper["data"] == light_spec()
    assert str(tmp_path) in str(files[0])
    # 覆盖到的目录只有 data-dir 内
    assert list(tmp_path.iterdir()) == [tmp_path / "spec-cache"]

    # 第二次命中缓存：不联网
    again = client.get_many([SPEC_LIGHT])
    assert again[SPEC_LIGHT] == light_spec()
    assert len(http.calls) == 1
    assert client.get(SPEC_LIGHT) == light_spec()
    assert len(http.calls) == 1


def test_cache_valid_for_at_least_24h_then_refetches(tmp_path):
    http = FakeHttp()
    clock = FakeClock(1000.0)
    client = SpecClient(tmp_path, http_get=http, clock=clock, ttl_seconds=24 * 3600, timeout=8.0)
    assert client.get(SPEC_LIGHT) is not None
    clock.advance(24 * 3600 - 1)
    assert client.get(SPEC_LIGHT) is not None
    assert len(http.calls) == 1, "24 小时内应继续使用缓存"
    clock.advance(2)
    assert client.get(SPEC_LIGHT) is not None
    assert len(http.calls) == 2, "超过 TTL 应重新抓取"
    wrapper = json.loads(cache_files(tmp_path)[0].read_text(encoding="utf-8"))
    assert wrapper["fetchedAt"] == clock.now


def test_failure_returns_none_and_uses_short_negative_cache(tmp_path):
    http = FakeHttp(raises=requests.Timeout("simulated timeout"))
    clock = FakeClock(1000.0)
    client = SpecClient(tmp_path, http_get=http, clock=clock, ttl_seconds=86400.0, negative_ttl_seconds=60.0)
    assert client.get(SPEC_LIGHT) is None
    assert len(http.calls) == 1
    assert cache_files(tmp_path) == [], "失败响应不落缓存"
    # 负缓存内不重复等待超时
    assert client.get(SPEC_LIGHT) is None
    assert len(http.calls) == 1
    clock.advance(61)
    assert client.get(SPEC_LIGHT) is None
    assert len(http.calls) == 2
    # 恢复后成功，并解除负缓存
    http.raises = None
    clock.advance(61)
    assert client.get(SPEC_LIGHT) == light_spec()
    assert len(http.calls) == 3
    clock.advance(60.1)
    assert client.get(SPEC_LIGHT) == light_spec()
    assert len(http.calls) == 3


@pytest.mark.parametrize(
    "response_kwargs",
    [
        {"status_code": 500},
        {"status_code": 404},
        {"payload_factory": lambda spec_type: {"no_services": True}},
        {"payload_factory": lambda spec_type: []},
        {"payload_factory": lambda spec_type: {"services": "nope"}},
        {"json_error": ValueError("bad json")},
    ],
)
def test_malformed_or_error_responses_are_treated_as_failure(tmp_path, response_kwargs):
    kwargs = dict(response_kwargs)
    if "payload_factory" not in kwargs:
        kwargs["payload_factory"] = lambda spec_type: light_spec()
    http = FakeHttp(**kwargs)
    client = SpecClient(tmp_path, http_get=http, clock=FakeClock(1000.0))
    assert client.get(SPEC_LIGHT) is None
    assert cache_files(tmp_path) == []


def test_timeout_is_clamped_to_8_seconds(tmp_path):
    http = FakeHttp()
    client = SpecClient(tmp_path, http_get=http, clock=FakeClock(1000.0), timeout=30.0)
    assert client.get(SPEC_LIGHT) is not None
    assert http.calls[0]["timeout"] <= 8.0

    http2 = FakeHttp()
    client2 = SpecClient(tmp_path / "small", http_get=http2, clock=FakeClock(1000.0), timeout=0.5)
    assert client2.get(SPEC_LIGHT) is not None
    assert http2.calls[0]["timeout"] == 0.5


def test_default_http_get_is_requests_with_timeout(monkeypatch, tmp_path):
    calls: dict = {}

    def fake_get(url, params=None, timeout=None, headers=None):
        calls.update({"url": url, "params": params, "timeout": timeout, "headers": headers})
        return FakeResponse(light_spec())

    monkeypatch.setattr("app.spec_client.requests.get", fake_get)
    client = SpecClient(tmp_path, clock=FakeClock(1000.0))
    assert client.get(SPEC_LIGHT) == light_spec()
    assert calls["params"] == {"type": SPEC_LIGHT}
    assert calls["timeout"] <= 8.0 and calls["timeout"] > 0
    assert "User-Agent" in calls["headers"]


def test_concurrent_fetches_are_bounded(tmp_path):
    http = FakeHttp(delay=0.05)
    clock = FakeClock(1000.0)
    client = SpecClient(tmp_path, http_get=http, clock=clock, timeout=8.0, max_workers=3)
    spec_types = [f"urn:miot-spec-v2:device:light:0000A001:test-{index}:1" for index in range(10)]
    started = time.monotonic()
    result = client.get_many(spec_types + spec_types)
    elapsed = time.monotonic() - started
    assert len(result) == 10 and all(value is not None for value in result.values())
    assert len(http.calls) == 10
    assert http.max_active <= 3, f"并发超过上限: {http.max_active}"
    assert http.max_active >= 2, "应实际并发抓取（限量而非串行）"
    assert elapsed < 0.5, f"并发抓取耗时过长: {elapsed}"
    assert len(cache_files(tmp_path)) == 10


def test_corrupt_cache_file_is_ignored_and_refetched(tmp_path):
    http = FakeHttp()
    clock = FakeClock(1000.0)
    client = SpecClient(tmp_path, http_get=http, clock=clock)
    assert client.get(SPEC_LIGHT) is not None
    path = cache_files(tmp_path)[0]
    path.write_text("{not valid json", encoding="utf-8")
    assert client.get(SPEC_LIGHT) == light_spec()
    assert len(http.calls) == 2
    # 结构不对的缓存（没有 services）也会被忽略
    wrapper = json.loads(cache_files(tmp_path)[0].read_text(encoding="utf-8"))
    wrapper["data"] = {"nope": True}
    path.write_text(json.dumps(wrapper), encoding="utf-8")
    assert client.get(SPEC_LIGHT) == light_spec()
    assert len(http.calls) == 3


def test_get_many_empty_and_get_missing(tmp_path):
    http = FakeHttp()
    client = SpecClient(tmp_path, http_get=http, clock=FakeClock(1000.0))
    assert client.get_many([]) == {}
    assert len(http.calls) == 0
    assert client.get("") is None
    assert len(http.calls) == 0

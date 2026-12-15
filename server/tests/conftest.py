"""共享 fixture。"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.helpers import FakeApiState, FakeClock, FakeSpecClient, all_specs, build_service


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(1000.0)


@pytest.fixture
def bare_client(tmp_path: Path):
    """welcome 状态、没有 auth.json 的客户端。"""
    app, service = build_service(tmp_path, clock=FakeClock(1000.0))
    with TestClient(app) as client:
        yield client


@pytest.fixture
def demo_client(tmp_path: Path):
    """--demo 启动的客户端（不读取账号、不联网）。"""
    app, service = build_service(tmp_path, demo=True, clock=FakeClock(1000.0))
    with TestClient(app) as client:
        yield client

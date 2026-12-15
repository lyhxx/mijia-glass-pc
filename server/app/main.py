"""FastAPI 应用工厂：路由、CORS、统一错误响应。"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import Body, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import Settings, default_data_dir
from .errors import ApiError
from .mijia_service import BackendService
from .models import (
    ControlRequest,
    ControlResponse,
    DemoEnterResponse,
    DeviceInsight,
    HealthResponse,
    QrPollResponse,
    QrStartResponse,
    SceneRunResponse,
    Snapshot,
    StatusResponse,
)

logger = logging.getLogger("mijia_glass.app")
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    400: {"model": dict, "description": "CAPABILITY_UNSUPPORTED"},
    401: {"model": dict, "description": "AUTH_REQUIRED"},
    409: {"model": dict, "description": "NO_ACTIVE_SESSION / DEVICE_OFFLINE"},
    422: {"model": dict, "description": "INVALID_VALUE"},
    404: {"model": dict, "description": "NOT_FOUND / DEVICE_NOT_FOUND / SCENE_NOT_FOUND / QR_SESSION_NOT_FOUND"},
    502: {"model": dict, "description": "MIJIA_ERROR / SCENE_FAILED / QR_FAILED"},
}


def create_app(
    settings: Settings | None = None,
    *,
    service: BackendService | None = None,
    api_factory: Any | None = None,
    spec_http_get: Any | None = None,
    clock: Any | None = None,
) -> FastAPI:
    """创建 FastAPI 应用。测试可注入 service / api_factory / spec_http_get / clock。"""
    if settings is None:
        settings = Settings(data_dir=default_data_dir())
    settings.ensure_data_dir()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            backend = getattr(application.state, "service", None)
            if backend is not None:
                backend.shutdown()

    app = FastAPI(
        title="米家桌面 · 流光 · 本地后端",
        version=settings.version,
        description="仅监听 127.0.0.1 的本地 FastAPI 服务；接口契约见 docs/API_CONTRACT.md。",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    backend = service or BackendService(
        settings,
        api_factory=api_factory,
        spec_http_get=spec_http_get,
        clock=clock,
    )
    app.state.service = backend
    app.state.settings = settings

    # ---------------- 统一错误结构 ----------------
    @app.exception_handler(ApiError)
    async def api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, _exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "INVALID_VALUE", "message": "请求参数不完整或格式不正确，请检查后重试"}},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        status = exc.status_code
        if status == 404:
            code, message = "NOT_FOUND", "接口不存在"
        elif status == 405:
            code, message = "METHOD_NOT_ALLOWED", "不支持该请求方法"
        else:
            code, message = f"HTTP_{status}", "请求无法完成，请稍后重试"
        headers = getattr(exc, "headers", None)
        return JSONResponse(
            status_code=status,
            content={"error": {"code": code, "message": message}},
            headers=headers,
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
        # 只记录异常类型与路径，绝不输出请求体/凭据/异常文本（可能含 loginUrl）
        logger.error("未处理异常: %s (%s %s)", type(exc).__name__, request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_ERROR", "message": "服务内部出现错误，请稍后重试"}},
        )

    # ---------------- 路由 ----------------
    @app.get("/api/health", response_model=HealthResponse)
    def health() -> dict[str, Any]:
        return {"ok": True, "version": settings.version, "pid": os.getpid()}

    @app.get("/api/status", response_model=StatusResponse)
    def status() -> dict[str, Any]:
        return backend.status()

    @app.post("/api/demo/enter", response_model=DemoEnterResponse)
    def demo_enter() -> dict[str, Any]:
        return backend.enter_demo()

    @app.post("/api/session/leave", response_model=StatusResponse)
    def session_leave() -> dict[str, Any]:
        return backend.leave_session()

    @app.post("/api/auth/qr", response_model=QrStartResponse)
    def auth_qr_start() -> dict[str, Any]:
        return backend.qr_start()

    @app.get("/api/auth/qr/{session_id}", response_model=QrPollResponse)
    def auth_qr_poll(session_id: str) -> dict[str, Any]:
        return backend.qr_poll(session_id)

    @app.post("/api/auth/logout", response_model=StatusResponse)
    def auth_logout() -> dict[str, Any]:
        return backend.logout()

    @app.get("/api/snapshot", response_model=Snapshot, responses=ERROR_RESPONSES)
    def snapshot(refresh: bool = Query(default=False)) -> dict[str, Any]:
        return backend.get_snapshot(refresh=refresh)

    @app.get("/api/devices/{device_id}/insights", response_model=DeviceInsight, responses=ERROR_RESPONSES)
    def device_insights(device_id: str) -> dict[str, Any]:
        return backend.get_device_insight(device_id)

    @app.post("/api/devices/{device_id}/control", response_model=ControlResponse, responses=ERROR_RESPONSES)
    def device_control(device_id: str, payload: ControlRequest = Body(...)) -> dict[str, Any]:
        return backend.control(device_id, payload.capability, payload.value)

    @app.post("/api/scenes/{scene_id}/run", response_model=SceneRunResponse, responses=ERROR_RESPONSES)
    def scene_run(scene_id: str) -> dict[str, Any]:
        return backend.run_scene(scene_id)

    return app

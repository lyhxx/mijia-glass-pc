"""统一错误类型与错误响应 {"error": {"code", "message"}}。"""
from __future__ import annotations

from typing import Any


class ApiError(Exception):
    """带 HTTP 状态码与契约错误码的业务异常。message 必须是面向用户的中文说明。"""

    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message

    def to_payload(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message}}


# ---- 契约中明确列出的错误码 ----
def no_active_session() -> ApiError:
    return ApiError(409, "NO_ACTIVE_SESSION", "当前没有进行中的会话，请先进入演示模式或登录米家账号")


def auth_required() -> ApiError:
    return ApiError(401, "AUTH_REQUIRED", "米家登录已失效，请重新扫码登录")


def invalid_value(message: str) -> ApiError:
    return ApiError(422, "INVALID_VALUE", message)


def capability_unsupported(message: str = "该设备不支持这项控制") -> ApiError:
    return ApiError(400, "CAPABILITY_UNSUPPORTED", message)


def device_offline(device_name: str) -> ApiError:
    return ApiError(409, "DEVICE_OFFLINE", f"「{device_name}」当前离线，暂时无法控制")


def device_not_found() -> ApiError:
    return ApiError(404, "DEVICE_NOT_FOUND", "没有找到这台设备，请刷新后重试")


def mijia_error(message: str = "米家服务暂时不可用，请稍后重试") -> ApiError:
    return ApiError(502, "MIJIA_ERROR", message)


def scene_not_found() -> ApiError:
    return ApiError(404, "SCENE_NOT_FOUND", "没有找到这个场景，请刷新后重试")


def scene_failed() -> ApiError:
    return ApiError(502, "SCENE_FAILED", "场景执行失败，请稍后重试")


def qr_session_not_found() -> ApiError:
    return ApiError(404, "QR_SESSION_NOT_FOUND", "登录会话不存在或已结束，请重新获取二维码")


def qr_failed(message: str = "获取登录二维码失败，请检查网络后重试") -> ApiError:
    return ApiError(502, "QR_FAILED", message)


def internal_error(message: str = "服务内部出现错误，请稍后重试") -> ApiError:
    return ApiError(500, "INTERNAL_ERROR", message)

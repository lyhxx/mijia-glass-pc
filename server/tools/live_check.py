#!/usr/bin/env python
r"""真实进程验收脚本（可重复运行）。

用临时 data-dir 启动 `server/run.py`（welcome，无任何真实账号数据），用 curl 走一轮演示模式接口，
最后关闭 uvicorn 进程并确认端口已释放。完全不访问真实米家账号，也不访问外网。

用法：server\.venv\Scripts\python.exe server/tools/live_check.py [--port N] [--keep-data]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent.parent
CURL = shutil.which("curl.exe") or shutil.which("curl")


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex(("127.0.0.1", port)) == 0


class Client:
    def __init__(self, base: str, workdir: Path) -> None:
        self.base = base
        self.workdir = workdir
        self.counter = 0

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, str, str]:
        if CURL:
            return self._curl(method, path, body)
        return self._urllib(method, path, body)

    def _curl(self, method: str, path: str, body: dict | None) -> tuple[int, str, str]:
        self.counter += 1
        body_file = self.workdir / f"body-{self.counter}.json"
        args = [CURL, "-sS", "-m", "25", "-X", method, "-o", str(body_file),
                "-w", "%{http_code}|%{content_type}", self.base + path]
        if body is not None:
            body_file.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
            args += ["-H", "Content-Type: application/json", "--data-binary", "@" + str(body_file)]
        result = subprocess.run(args, capture_output=True)
        if result.returncode != 0:
            raise RuntimeError("curl failed: " + result.stderr.decode("utf-8", "replace"))
        code_text, _, ctype = result.stdout.decode("utf-8").partition("|")
        text = body_file.read_text(encoding="utf-8") if body_file.exists() else ""
        return int(code_text), ctype, text

    def _urllib(self, method: str, path: str, body: dict | None) -> tuple[int, str, str]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                return response.status, response.headers.get("Content-Type", ""), response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            return error.code, error.headers.get("Content-Type", ""), error.read().decode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0, help="端口（默认选一个空闲端口）")
    parser.add_argument("--keep-data", action="store_true", help="结束后保留临时 data-dir 便于排查")
    args = parser.parse_args(argv)
    port = args.port or free_port()
    base = f"http://127.0.0.1:{port}"
    data_dir = Path(tempfile.mkdtemp(prefix="mijia-live-data-"))
    workdir = Path(tempfile.mkdtemp(prefix="mijia-live-curl-"))
    client = Client(base, workdir)
    python = sys.executable
    proc = subprocess.Popen(
        [python, str(SERVER_DIR / "run.py"), "--port", str(port), "--data-dir", str(data_dir)],
        cwd=str(SERVER_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    failed = False

    def expect(condition: bool, label: str, detail: object = "") -> None:
        nonlocal failed
        if condition:
            print(f"[ok] {label}")
        else:
            failed = True
            print(f"[FAIL] {label}: {detail}")

    try:
        health = None
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"server exited early: {proc.returncode}")
            try:
                code, _, raw = client.call("GET", "/api/health")
                if code == 200 and raw:
                    health = json.loads(raw)
                    break
            except Exception:
                pass
            time.sleep(0.3)
        if health is None:
            raise RuntimeError("health check timeout")
        print("health:", health)
        # 注意：Windows venv 的 python.exe 是启动器，真正的 uvicorn 是它的子进程，pid 不必等于 proc.pid
        expect(health.get("ok") is True and health.get("version") == "1.0.0" and isinstance(health.get("pid"), int) and health["pid"] > 0, "GET /api/health")

        code, ctype, raw = client.call("GET", "/api/status")
        status = json.loads(raw)
        expect(code == 200 and status.get("mode") == "welcome" and status.get("authenticated") is False, "GET /api/status (welcome)")
        expect(status.get("account") is None, "welcome account=null")

        code, _, raw = client.call("GET", "/api/snapshot")
        expect(code == 409 and json.loads(raw)["error"]["code"] == "NO_ACTIVE_SESSION", "GET /api/snapshot (welcome) -> 409 NO_ACTIVE_SESSION")

        code, _, raw = client.call("POST", "/api/demo/enter", {})
        entered = json.loads(raw)
        snapshot = entered.get("snapshot", {})
        print("demo summary:", snapshot.get("summary"))
        expect(code == 200 and entered.get("status", {}).get("mode") == "demo", "POST /api/demo/enter")
        expect(snapshot.get("summary") == {"deviceCount": 19, "onlineCount": 18, "roomCount": 10, "sceneCount": 7}, "demo summary counts")

        code, _, raw = client.call("GET", "/api/snapshot")
        again = json.loads(raw)
        expect(code == 200 and again.get("mode") == "demo", "GET /api/snapshot (demo)")

        code, _, raw = client.call("POST", "/api/devices/yunqi-living-ceiling/control", {"capability": "brightness", "value": 60})
        controlled = json.loads(raw)
        expect(code == 200 and controlled.get("message") == "已调至 60%" and controlled["device"]["state"]["brightness"] == 60, "POST control brightness -> 60")

        code, _, raw = client.call("GET", "/api/snapshot")
        devices = {device["id"]: device for device in json.loads(raw)["devices"]}
        expect(devices["yunqi-living-ceiling"]["state"]["brightness"] == 60, "control persisted in snapshot")

        code, _, raw = client.call("POST", "/api/devices/yunqi-living-ceiling/control", {"capability": "brightness", "value": 101})
        expect(code == 422 and json.loads(raw)["error"]["code"] == "INVALID_VALUE", "invalid value -> 422 INVALID_VALUE")
        code, _, raw = client.call("POST", "/api/devices/yunqi-second-ceiling/control", {"capability": "power", "value": True})
        expect(code == 409 and json.loads(raw)["error"]["code"] == "DEVICE_OFFLINE", "offline device -> 409 DEVICE_OFFLINE")

        code, _, raw = client.call("POST", "/api/scenes/scene-movie/run", {})
        expect(code == 200 and json.loads(raw).get("ok") is True, "POST /api/scenes/scene-movie/run")
        code, _, raw = client.call("GET", "/api/snapshot")
        devices = {device["id"]: device for device in json.loads(raw)["devices"]}
        expect(devices["yunqi-living-ceiling"]["state"]["brightness"] == 18 and devices["yunqi-sheer-curtain"]["state"]["position"] == 0, "scene changed device states")

        code, _, raw = client.call("POST", "/api/scenes/not-a-scene/run", {})
        expect(code == 404 and json.loads(raw)["error"]["code"] == "SCENE_NOT_FOUND", "unknown scene -> 404 SCENE_NOT_FOUND")

        code, _, raw = client.call("POST", "/api/session/leave", {})
        expect(code == 200 and json.loads(raw).get("mode") == "welcome", "POST /api/session/leave")
        code, _, raw = client.call("GET", "/api/snapshot")
        expect(code == 409, "snapshot after leave -> 409")
    except Exception as exc:  # noqa: BLE001
        failed = True
        print(f"[FAIL] unexpected {type(exc).__name__}: {exc}")
    finally:
        try:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/pid", str(proc.pid), "/T", "/F"], capture_output=True)
        except Exception:
            pass
        try:
            proc.wait(timeout=15)
        except Exception:
            pass
        time.sleep(0.3)
        still_open = port_open(port)
        print("server stopped; port still open:", still_open)
        if still_open:
            failed = True
        try:
            output = proc.stdout.read() if proc.stdout is not None else ""
        except Exception:
            output = ""
        if failed:
            print("---- server log (tail) ----")
            print("\n".join(output.splitlines()[-30:]))
        else:
            print("server log lines:", len(output.splitlines()))
        shutil.rmtree(workdir, ignore_errors=True)
        if args.keep_data:
            print("kept data dir:", data_dir)
        else:
            shutil.rmtree(data_dir, ignore_errors=True)
    print("ALL LIVE CHECKS PASSED" if not failed else "LIVE CHECKS FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

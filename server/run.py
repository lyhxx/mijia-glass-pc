"""米家桌面 · 流光 —— 本地后端入口。

用法：
    python server/run.py --port 8765 --data-dir <dir> [--demo]
只监听 127.0.0.1。所有持久化（auth.json、spec-cache、qr-staging）都在 --data-dir 内。
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

# 允许从任意 cwd 以脚本方式启动：保证 `app` 包可导入
SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from app.config import DEFAULT_PORT, HOST, Settings, default_data_dir  # noqa: E402
from app.main import create_app  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mijia-server", description="米家桌面 · 流光 本地后端服务")
    parser.add_argument("--port", type=int, default=int(os.environ.get("MIJIA_GLASS_PORT") or DEFAULT_PORT), help="监听端口（仅 127.0.0.1）")
    parser.add_argument("--data-dir", default=None, help="持久化目录（auth.json、spec-cache 等）")
    parser.add_argument("--demo", action="store_true", help="以演示模式启动（不读取账号、不联网）")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not (1 <= int(args.port) <= 65535):
        print("--port 必须在 1-65535 之间", file=sys.stderr)
        return 2
    data_dir = Path(args.data_dir).expanduser() if args.data_dir else default_data_dir()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = Settings(data_dir=data_dir, port=int(args.port), demo=bool(args.demo))
    app = create_app(settings)
    import uvicorn

    uvicorn.run(app, host=HOST, port=settings.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

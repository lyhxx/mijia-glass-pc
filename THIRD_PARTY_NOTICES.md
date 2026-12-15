# 第三方组件与许可说明

本项目（「米家桌面 · 流光」）**整体以 GNU General Public License v3.0 or later（GPL-3.0-or-later）许可证发布**，Copyright (C) 2026 lyhxx。完整许可文本见 [`LICENSE`](LICENSE)；版权与源代码获取说明见 [`NOTICE`](NOTICE)。

米家接口 `mijiaAPI` 采用 GPL-3.0-or-later，安装包中的 `mijia-server.exe` 打包了该库，因此本项目的发布版本按 GPL-3.0-or-later 分发。每个版本的对应源代码位于本仓库对应的 `v<version>` 标签，并在 GitHub Release 中附带源码归档（`MiHomeGlass-<version>-Source.zip`）。你可以依照 GPL-3.0-or-later 运行、研究、修改和再分发本程序；再分发时须保留许可与版权声明，并按 GPL 要求提供完整对应源代码。

以下第三方组件随项目或安装包分发，其版权与许可归各自作者所有：

| 组件 | 用途 | 许可 | 链接 |
| --- | --- | --- | --- |
| Liquid Glass UI（bilalgursen/liquid-glass） | 玻璃交互组件（源码位于 `src/components/liquid-glass/`，保持原样） | MIT | https://liquidglass.onemorethink.dev/docs |
| mijiaAPI 5.0.0（Do1e/mijia-api） | 米家账号登录、设备与场景接口 | GPL-3.0-or-later | https://github.com/Do1e/mijia-api |
| Electron | 桌面运行时 | MIT | https://www.electronjs.org/ |
| React / React DOM | UI 运行时 | MIT | https://react.dev/ |
| Vite / Tailwind CSS | 构建与样式工具 | MIT | https://vite.dev/ · https://tailwindcss.com/ |
| FastAPI / Starlette / Uvicorn / Pydantic | 本地 sidecar API | MIT / BSD-3-Clause / BSD-3-Clause / MIT | https://fastapi.tiangolo.com/ |
| qrcode / Pillow / pycryptodome / requests | 二维码与后端依赖 | BSD / HPND / BSD-2-Clause / Apache-2.0 | 各项目仓库 |
| Hugeicons | 界面图标 | Hugeicons Free License | https://hugeicons.com/ |
| Fraunces / Figtree / Noto Serif SC / Noto Sans SC | 字体（经 Fontsource 打包） | SIL OFL 1.1 | https://fontsource.org/ |
| PyInstaller | 后端单文件打包（构建期） | GPL-2.0-or-later with bootloader exception | https://pyinstaller.org/ |
| electron-builder | Windows 安装包构建（构建期） | MIT | https://www.electron.build/ |

说明：

- 上述 MIT、BSD、Apache-2.0、OFL 等第三方许可与 GPL-3.0-or-later 兼容，它们各自的原始声明保持不变。
- Liquid Glass UI 组件的 MIT 许可证头保留在源文件中；字体许可证文本位于对应的 `@fontsource-variable` npm 包内。
- PyInstaller 的 bootloader exception 允许将其启动器用于不同许可的程序，本项目整体仍按 GPL-3.0-or-later 分发。
- `mijiaAPI` 的完整许可文本与源文件位于其发布仓库；本项目已将其许可证全文作为 `LICENSE` 随仓库、安装包及绿色解压版 ZIP 分发。
- 本文件与 `LICENSE` 不提供任何担保；本文件不构成法律意见。

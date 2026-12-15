# 第三方组件与许可说明

本项目的原创代码以 MIT 许可证提供（见 `LICENSE`）。以下第三方组件随项目或安装包分发，其版权与许可归各自作者所有：

| 组件 | 用途 | 许可 | 链接 |
| --- | --- | --- | --- |
| Liquid Glass UI（bilalgursen/liquid-glass） | 玻璃交互组件（源码位于 `src/components/liquid-glass/`，保持原样） | MIT | https://liquidglass.onemorethink.dev/docs |
| mijiaAPI 5.0.0（Do1e/mijia-api） | 米家账号登录、设备与场景接口 | GPL-3.0 | https://github.com/Do1e/mijia-api |
| Electron | 桌面运行时 | MIT | https://www.electronjs.org/ |
| React / React DOM | UI 运行时 | MIT | https://react.dev/ |
| Vite / Tailwind CSS | 构建与样式工具 | MIT | https://vite.dev/ · https://tailwindcss.com/ |
| FastAPI / Starlette / Uvicorn / Pydantic | 本地 sidecar API | MIT / BSD-3-Clause / BSD-3-Clause / MIT | https://fastapi.tiangolo.com/ |
| qrcode / Pillow / pycryptodome / requests | 二维码与后端依赖 | BSD / HPND / BSD-2-Clause / Apache-2.0 | 各项目仓库 |
| Hugeicons | 界面图标 | Hugeicons Free License | https://hugeicons.com/ |
| Fraunces / Figtree / Noto Serif SC / Noto Sans SC | 字体（经 Fontsource 打包） | SIL OFL 1.1 | https://fontsource.org/ |
| PyInstaller | 后端单文件打包（构建期） | GPL-2.0 with bootloader exception | https://pyinstaller.org/ |
| electron-builder | Windows 安装包构建（构建期） | MIT | https://www.electron.build/ |

> 说明：`mijiaAPI` 采用 GPL-3.0。安装包中的 `mijia-server.exe` 打包了该库；如对外分发安装包，请同时遵守 GPL-3.0 的相应义务（提供对应源码或书面报价等），并保留其版权声明。本文件不是法律意见。

字体通过 `@fontsource-variable` 包打包，许可证文本位于对应 npm 包内。Liquid Glass UI 组件的 MIT 许可证头保留在源文件中。

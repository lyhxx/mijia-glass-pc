# 更新日志

本项目的版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)，发布记录遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 的结构。

## [1.0.0] - 2026-12-15

首个公开版本。

### 新增

- Windows 桌面端「米家桌面 · 流光」：Electron 无边框窗口、自绘标题栏、单实例运行、开机自启动与安全 preload 桥。
- 概览、设备、场景、能耗、设置、欢迎/扫码连接 6 个页面，支持晨光 / 暮色主题。
- 基于 Liquid Glass UI 原始组件的玻璃交互：按钮、分段选择、下拉、弹窗、滑块、开关、Toast 等。
- 米家接入后端：`mijiaAPI 5.0.0` 二维码登录状态机、家庭/设备/共享设备读取、场景执行、设备控制、miot-spec 规格缓存与自动同步。
- 演示空间：2 个家庭、19 台设备、10 个房间、7 个场景与完整能耗看板，支持真实控制与场景联动。
- 设备详情控制：灯光亮度/色温、空调温度/模式/风速、窗帘开合、加湿器湿度、音箱音量、开关插座等。
- 标题栏、欢迎页、设置页与 `/api/health` 统一显示软件版本号；`package.json` 为版本号唯一来源。
- 分发版本：`MiHomeGlass-<version>-Setup.exe`（NSIS 安装版）与 `MiHomeGlass-<version>-Portable.exe`（单文件便携版），附 `SHA256SUMS.txt`。
- GitHub Actions：`CI` 工作流执行测试与前端构建；`Release Windows` 工作流在 `v*` 标签或手动触发时构建双版本并发布 GitHub Release。
- 后端 132 项 pytest 测试与真实 uvicorn 进程冒烟脚本。

### 已知边界

- 构建环境无法连接 `account.xiaomi.com`，真实米家账号扫码与真实设备控制尚未实机验证；QR 状态机与真实模式适配通过构造数据的自动化测试覆盖。
- 真实账号的能耗看板暂未接入；设备新增/重命名/场景编排仍需在米家 App 中完成。
- 当前安装包与便携版未做代码签名。

[1.0.0]: https://github.com/lyhxx/mijia-glass-pc/releases/tag/v1.0.0

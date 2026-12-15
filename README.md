<div align="center">

  <img src="docs/screenshots/icon.png" width="92" alt="米家桌面 · 流光" />

  # 米家桌面 · 流光

  **一扇会折射光的 Windows 米家窗口。**  
  把灯光、温度、帘影与场景，收进桌面上一扇温暖、安静的窗口里。

  Windows 10 / 11 x64 · 当前版本 **v1.0.0**

  [![CI](https://github.com/lyhxx/mijia-glass-pc/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/lyhxx/mijia-glass-pc/actions/workflows/ci.yml) [![Release Windows](https://github.com/lyhxx/mijia-glass-pc/actions/workflows/release.yml/badge.svg)](https://github.com/lyhxx/mijia-glass-pc/actions/workflows/release.yml) [![Version](https://img.shields.io/github/package-json/v/lyhxx/mijia-glass-pc?label=version&color=2f8d75)](https://github.com/lyhxx/mijia-glass-pc/releases) [![Latest release](https://img.shields.io/github/v/release/lyhxx/mijia-glass-pc?label=release)](https://github.com/lyhxx/mijia-glass-pc/releases) [![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-2f8d75.svg)](LICENSE) [![](https://img.shields.io/badge/powered_by-dsh-4D6BFE?style=flat-square&logo=deepseek&logoColor=white)](https://github.com/deepseek-ai/deepseek-harness)

  [版本与下载](#版本与下载) · [功能](#功能一览) · [界面预览](#界面预览) · [使用指南](#使用指南) · [常见问题](#常见问题) · [开发文档](docs/DEVELOPMENT.md)

</div>

> 本项目是独立开发的**非官方第三方客户端**，与小米公司没有隶属关系。「米家」「米家 App」等名称与商标归其权利人所有，请仅用于个人自用与学习。

![米家桌面 · 流光 — 晨光主题概览](docs/screenshots/overview-light.webp)

## 这是什么

「米家桌面 · 流光」是一款面向 Windows 的米家桌面客户端。它不是把手机界面简单拉宽，而是为 PC 重新设计了一套「家的驾驶舱」：

- **概览**：随日期与时段变化的问候、会呼吸的居家光景插画、室内温湿度、常用设备与快捷场景。
- **设备**：按房间浏览、搜索设备，点开任意设备即可调节灯光亮度与色温、空调温度 / 模式 / 风速、窗帘开合、加湿器湿度、音箱音量等。
- **场景**：一键执行米家 App 里的手动场景，灯光、空调与窗帘会一起回应。
- **用电与历史**：演示空间里的计量插座与开关会显示当前功率、近 7 天每天的用电量与七日合计；真实账号按已核对型号读取米家云端统计（目前米家智能插座3 已核对并按 0.01 kWh/格换算），不猜测、不补造数据。支持历史统计的温湿度计会显示过去 24 小时曲线，否则只显示当前读数并说明原因。
- **设置**：晨光 / 暮色双主题、环境光动效、自动同步、开机自启动、扫码登录与退出。

不想连接账号？点「进入演示空间」即可体验一套准备了 2 个家庭、20 台设备、7 个场景的完整演示公寓，所有操作都会得到即时反馈。

## 版本与下载

**最新版本：v1.0.0（2026-12-15）** · [查看更新日志](CHANGELOG.md) · [GitHub Releases](https://github.com/lyhxx/mijia-glass-pc/releases/latest)

| 版本 | 文件名 | 适合谁 |
| --- | --- | --- |
| **安装版** | `MiHomeGlass-1.0.0-Setup.exe` | 希望像普通软件一样安装、从桌面或开始菜单启动、在「应用和功能」里卸载 |
| **便携版** | `MiHomeGlass-1.0.0-Portable.exe` | 希望免安装、放进 U 盘或任意文件夹直接运行；首次启动会稍慢几秒 |
| **源代码** | `MiHomeGlass-1.0.0-Source.zip` | 对应源码，按 GPL-3.0-or-later 提供，可用于构建与审计 |
| **校验文件** | `SHA256SUMS.txt` | 下载后核对文件完整性 |

从 [GitHub Releases](https://github.com/lyhxx/mijia-glass-pc/releases/latest) 下载最新版本；也可以直接打开本地 `release/` 目录中的对应文件：[安装版](release/MiHomeGlass-1.0.0-Setup.exe)、[便携版](release/MiHomeGlass-1.0.0-Portable.exe)、[对应源代码](release/MiHomeGlass-1.0.0-Source.zip)、[SHA256 校验值](release/SHA256SUMS.txt)。

- 软件版本号显示在**窗口左上角**和**设置 → 关于**中。
- 当前版本**未进行代码签名**。如果 Windows SmartScreen 弹出提醒，请先对照 `SHA256SUMS.txt` 核对文件，再选择「更多信息 → 仍要运行」。
- 更新方式：下载新版本。安装版可以直接覆盖安装；便携版替换旧的 exe 即可（用户数据与登录状态会保留）。

## 功能一览

| 模块 | 可以做什么 |
| --- | --- |
| 连接与登录 | 用米家 App 扫码连接真实账号；二维码等待 / 成功 / 过期 / 失败都有明确提示；也可以随时进入或退出演示空间 |
| 家庭 | 自动读取家庭与房间，在左侧切换不同家庭；每个家庭有独立的设备与场景数量 |
| 设备 | 按房间筛选、搜索名称或型号、仅看在线；收藏常用设备；查看和控制灯光、空调、窗帘、净化器、加湿器、风扇、开关插座、音箱、摄像头、扫地机器人等 |
| 场景 | 晨起、归家、观影、专注、入睡、离家等场景卡片，一键执行并看到设备联动；真实场景来自米家 App 的「手动场景」 |
| 能耗 | 演示空间提供全屋周用电总量、变化趋势、日均与高峰、7 日柱状图、设备用电构成和文字洞察 |
| 用电与历史 | 带计量能力的插座与开关可看当前功率和云端用电记录（近 7 天每日数值与合计，演示空间另含累计电量）；支持历史统计的温湿度计可看过去 24 小时温度、湿度曲线（最低 / 平均 / 最高）；不支持或未核对的数据不展示并如实说明 |
| 外观 | 晨光 / 暮色双主题、动态环境光、离线可用的中文字体与细腻的玻璃动效；支持系统「减少动态效果」设置 |
| 桌面体验 | 无边框窗口与自绘标题栏、最小化 / 最大化 / 关闭、开机自启动、自动后台同步、通知与操作结果提示 |

## 界面预览

| 欢迎 / 连接 | 设备库 |
| --- | --- |
| ![欢迎页](docs/screenshots/welcome.webp) | ![设备库](docs/screenshots/devices.webp) |

| 设备详情与控制 | 场景 |
| --- | --- |
| ![设备详情](docs/screenshots/device-dialog.webp) | ![场景](docs/screenshots/scenes.webp) |

| 能耗看板 | 设置 |
| --- | --- |
| ![能耗](docs/screenshots/energy.webp) | ![设置](docs/screenshots/settings.webp) |

| 暮色主题 | 温湿度历史 |
| --- | --- |
| ![暮色主题概览](docs/screenshots/overview-dark.webp) | ![温湿度历史](docs/screenshots/sensor-dialog.webp) |

## 使用指南

### 安装或启动

1. 下载 `MiHomeGlass-1.0.0-Setup.exe`，按向导选择安装目录；安装完成后从桌面或开始菜单启动「米家桌面 · 流光」。
2. 或者直接双击 `MiHomeGlass-1.0.0-Portable.exe`，无需安装。
3. 首次打开会看到连接页，可以：
   - 点 **进入演示空间**：不需要账号，不联网，也不读取真实设备；演示数据只存在于本次运行中。
   - 点 **用米家 App 扫码连接**：打开手机米家 App，点右上角「扫一扫」，扫描窗口中的二维码并确认；成功后会自动同步你的家庭、设备和手动场景。

### 演示空间怎么玩

1. 在概览页点「一键回家」，灯光与空调会按场景联动；按钮短暂显示「已到家」后恢复。
2. 点任意设备卡片（例如「书房屏幕挂灯」）打开详情，试着拖动亮度 / 色温滑块，或者切换电源。也可以直接点卡片右下角的开关。
3. 到「设备」页搜索「空调」、按房间筛选或打开「仅看在线」；「次卧吸顶灯」处于离线状态，可以用来查看离线提示。
4. 到「场景」页执行「观影模式」或「晚安模式」，再回设备页看看灯光的变化。
5. 在左侧「当前家庭」切换到「湖畔小院」，或者在「设置」里把主题换成「暮色」。
6. 想退出演示，到「设置 → 账号与连接 → 退出演示」。

### 日常使用小贴士

- **常用设备**：点设备卡片右上角的星标，可以把常看的设备固定在概览页；没有收藏时，概览会自动挑选一组推荐设备。
- **详情控制**：滑块放开后会立即生效；空调模式在下拉里选择，风速在分段按钮里选择。操作失败会自动回滚并提示原因。
- **自动同步**：真实账号默认每 30 秒静默同步一次，可在「设置 → 自动同步频率」改为 15 秒 / 1 分钟 / 2 分钟；也可以随时点「同步设备」。
- **退出登录**：在「设置 → 账号与连接」中退出，会删除保存在这台电脑上的登录凭据，下次需要重新扫码。

## 常见问题

### 扫码后提示「没有连上米家」或二维码加载失败

这台电脑需要能正常访问小米账号与服务。在受限网络、公司网络或部分代理规则下，扫码请求可能被拦截或超时。

1. 先在浏览器打开 `https://account.xiaomi.com` 与 `https://api.mijia.tech`，确认网络可达；
2. 如果开启了代理 / 加速器，尝试把 `account.xiaomi.com`、`*.xiaomi.com`、`api.mijia.tech` 设为直连，或暂时关闭代理；
3. 回到应用点「重新获取二维码」，二维码有效期为 120 秒；
4. 也可以先进入演示空间，确认应用本身工作正常。

### 为什么有些真实设备只能看，不能控制？

能否调节取决于米家为这个型号公开的能力：有些设备只提供状态读数（如温湿度计、摄像头），有些设备的可调项没有被客户端识别。对于只读或暂时无法识别的设备，应用会如实显示状态或给出说明，不会伪造开关。温湿度历史与用电记录同样取决于型号是否支持，详情页会展示可读取的数据或解释为什么暂时没有。

### 为什么真实账号的「能耗」看板没有数据？

全屋用电汇总还没有接入米家账号；页面会显示空状态说明。单台设备的历史只在确认了统计口径后展示：目前真实账号下已验证米家智能插座3 的日用电统计（原始值 × 0.01 kWh），详情页会显示近 7 天柱状图与合计；米家智能温湿度计3 mini 实测没有返回历史统计，页面只显示当前温湿度并说明原因。演示空间可以预览完整效果。

### 为什么有些插座或开关看不到用电量？

只有带计量模块的插座/开关才会提供用电记录。演示空间里的「书房智能插座」和「玄关墙壁开关」带有完整的演示数据；真实设备能否查看取决于具体型号是否提供功率读数，以及米家是否为它开放历史统计。真实用电记录只在型号的统计口径核对后按正确倍率换算展示（例如米家智能插座3 的云端日统计原始值要乘 0.01）；未经核对的型号不会把原始数字直接当作度数，详情页会说明原因。

### 为什么有些原本是英文的设备名变成中文了？

对于已知型号的米家官方英文产品名，应用会显示对应的中文产品名，并保留名称末尾的编号（例如多只温湿度计）；你自己设置的中文或英文名称不会被翻译。名称只在本地显示，不会改动米家账号里的设备名。

### Windows 提示「已保护你的电脑」

当前安装版和便携版没有购买代码签名证书，SmartScreen 会对新发布的应用给出提示。请核对下载文件与发布页 `SHA256SUMS.txt` 的校验值，确认一致后点击「更多信息 → 仍要运行」。

### 如何开机自动启动？

打开「设置 → 外观与体验 → 开机自动启动」。安装版会随 Windows 登录自动打开；便携版也可以开启，但请保持文件位置不变。

### 卸载后我的数据在哪里？

卸载程序会移除应用文件与快捷方式，但会保留个人数据。登录凭据与本地状态保存在 `%APPDATA%\米家桌面 · 流光`；需要彻底清除时，退出应用并手动删除该文件夹即可。

### 支持哪些系统？

目前提供 Windows 10 / 11 x64 的安装版与便携版，暂未提供 macOS 或 Linux 版本。

## 数据与隐私

- 没有自建云端账号，也没有统计埋点。
- 登录凭据只保存在这台电脑上，不会上传到第三方服务器；真实设备的控制请求直接发往米家服务。
- 演示空间不联网，所有操作只改变本次运行中的演示数据。
- 退出登录会删除本机凭据；卸载后可手动清理 `%APPDATA%\米家桌面 · 流光`。

## 真实模式与已知限制

- 真实模式依赖米家账号与网络环境。当前版本的构建环境无法访问小米账号域名，因此**真实账号扫码与真实设备控制尚未完成实机验证**；演示空间、界面交互和自动化测试已通过。
- 真实账号的设备可调项以米家实际返回的能力为准，部分型号可能只读或暂不支持；设备新增、重命名和场景编排仍需在米家 App 中完成。
- 全屋能耗看板目前仍是演示数据。真实账号已验证米家智能插座3 的日用电统计换算（0.01 kWh/格）；米家智能温湿度计3 mini 的统计接口没有返回历史数据，因此只显示当前读数。其他型号尚未核对统计口径前不会展示历史用电量，以免显示错误数值。
- 当前版本未签名，且需要 Windows 10 / 11 x64。

## 参与开发

开发环境、项目结构、接口说明、版本号规则、本地打包与 GitHub Actions 发布流程都整理在 [开发文档](docs/DEVELOPMENT.md) 中：

- [开发文档](docs/DEVELOPMENT.md)：环境搭建、架构、构建与双版本打包、发布流程、测试
- [API 契约](docs/API_CONTRACT.md) 与 [后端实现说明](docs/backend-notes.md)：米家接口适配与后端设计
- [更新日志](CHANGELOG.md)：每个版本的变化

## 致谢与许可

- 界面玻璃组件：[Liquid Glass UI](https://liquidglass.onemorethink.dev/docs)（MIT）
- 米家接口：[mijiaAPI](https://mijia-api.do1e.com/guide/introduction)（GPL-3.0-or-later）
- 字体：Fraunces、Figtree、Noto Serif SC、Noto Sans SC（SIL OFL 1.1）
- 图标：[Hugeicons](https://hugeicons.com/)

本项目**整体以 GNU General Public License v3.0 or later（GPL-3.0-or-later）许可证发布**，Copyright (C) 2026 lyhxx。你可以自由运行、研究、修改和再分发；分发本程序或修改版时，须按 GPL 的要求保留声明并提供完整对应源代码。

- 完整许可文本：[LICENSE](LICENSE) · 版权与保证声明：[NOTICE](NOTICE)
- 对应源代码：每个版本对应本仓库的 `v<version>` 标签，GitHub Release 中也会附带 `MiHomeGlass-<version>-Source.zip`。
- 第三方组件（Liquid Glass UI 等 MIT 许可、字体 OFL、`mijiaAPI` GPL-3.0-or-later）的声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

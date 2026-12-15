# 开发文档 · 米家桌面 · 流光

> 面向开发者与维护者。产品介绍、下载与使用说明见 [README](../README.md)。

## 1. 环境与启动

要求：Windows 10/11 x64、Node.js ≥ 20、npm、Python 3.12（`mijiaAPI 5.0.0` 要求 ≥ 3.10；本项目在 Node 24.15、Python 3.12.12 上构建验证）。

```powershell
git clone https://github.com/lyhxx/mijia-glass-pc.git
cd mijia-glass-pc

# 安装前端与 Electron 构建依赖（运行时依赖已被 Vite 打包，均在 devDependencies）
npm install

# Electron 45 的 npm 包不自带二进制，需要显式下载一次（安装版/绿色版打包脚本也会自动检查）
npm run setup:electron

# 创建 server/.venv（自动寻找本机 Python 3.10–3.13，包含 uv 管理的解释器）并安装后端依赖
npm run setup:server

# 启动桌面开发版：Vite + Electron；Electron 自动以随机端口启动本地 FastAPI sidecar
npm run dev
```

- 如果自动脚本找不到 Python：设置 `PYTHON` 环境变量指向 Python 3.12 的 `python.exe` 后重新运行；也可以手动执行 `py -3.12 -m venv server\.venv` 与 `server\.venv\Scripts\python.exe -m pip install -r server\requirements-dev.txt`。
- 如果 `npm install` 下载 Electron 二进制失败：`$env:ELECTRON_MIRROR="https://npmmirror.com/mirrors/electron/"; node node_modules\electron\install.js`。
- 某些 IDE 环境会设置 `ELECTRON_RUN_AS_NODE=1`；`scripts/launch-electron.mjs` 会自动清除该环境变量再启动 Electron。
- 仅用浏览器预览界面（仍需后端）：终端 A `npm run dev:api`（8765 端口），终端 B `npm run dev:browser`，打开 `http://127.0.0.1:5173`（Vite 已代理 `/api` → 8765）。

## 2. 架构

```text
Electron 主进程 (electron/main.cjs)
  · 无边框窗口 / 单实例 / 开机自启 / 外部链接拦截
  · 选择空闲端口，启动 Python sidecar（dev: 虚拟环境；prod: 打包 exe）
         │ contextBridge（contextIsolation + sandbox）
React 渲染进程 · React 19 + Vite + Tailwind CSS v4
  · src/components/liquid-glass/  Liquid Glass 原始组件（不改源码）
  · src/pages/ + src/components/  概览 / 设备 / 场景 / 能耗 / 设置
  · src/store/AppStore.tsx        应用状态、乐观更新、重试与回滚
         │ 本机 HTTP（127.0.0.1:<随机端口>，仅回环）
Python FastAPI sidecar (server/)
  · 模式状态机 welcome / demo / real
  · DemoStore：内存演示数据、控制与场景联动
  · mijia_service：凭据、快照缓存、控制、场景、QR 长轮询、串行锁
  · mijia_adapter + spec_client：miot-spec 解析、能力映射、规格缓存
         │ mijiaAPI 5.0.0
米家云 API（家庭 / 设备 / 场景 / 控制） · miot-spec.org
```

### 为什么是 Electron + Python sidecar

- 米家接口 [`mijiaAPI`](https://mijia-api.do1e.com/guide/introduction) 是成熟的 Python 库（GPL-3.0-or-later）。与其在 Node 中重写签名和加密，不如作为独立进程运行，边界清晰，也方便升级。由于发布版打包了该库，本项目整体以 GPL-3.0-or-later 分发。
- Electron 提供真正的 Windows 桌面窗口体验（无边框、自启动、本地文件），同时完整使用 Liquid Glass 的 React 组件。
- 后端只监听 `127.0.0.1` 的随机端口；前端不直接接触 `passToken` / `serviceToken`，由 preload 桥只暴露 API 地址与窗口/应用控制。
- 发布版通过 PyInstaller 把后端打成单个 `mijia-server.exe`，由 Electron 从 `resources/backend` 启动，用户无需安装 Python。

### 项目结构

```text
mijia-glass-pc/
├── .github/workflows/        ci.yml（测试/构建）与 release.yml（双版本发布）
├── electron/                  Electron 主进程与 preload
├── src/                       React 渲染进程
│   ├── components/liquid-glass/   Liquid Glass 组件（shadcn CLI 安装，源码保持原样）
│   ├── components/            品牌、标题栏、侧边栏、设备卡片、弹窗、QR 等
│   ├── pages/                 概览 / 设备 / 场景 / 能耗 / 设置；欢迎/连接页在 components 中
│   ├── store/                 AppStore（全局状态）
│   ├── lib/                   API 客户端、设备/场景元数据、版本、格式化
│   └── types.ts               与后端契约一致的类型
├── server/
│   ├── app/                   FastAPI、演示数据、米家适配、规格缓存、服务层
│   ├── tests/                 149 项 pytest
│   ├── tools/live_check.py    真实 uvicorn 进程冒烟脚本
│   ├── run.py                 后端入口
│   └── requirements*.txt
├── scripts/                   启动 Electron、构建 sidecar、图标、开发 API、校验和
├── build/                     icon.png / icon.ico
├── docs/                      DEVELOPMENT.md、API_CONTRACT.md、backend-notes.md、截图与调研资料
├── release/                   安装版、绿色解压版、源码归档、校验文件（gitignore 忽略）
├── CHANGELOG.md               更新日志
└── package.json               npm 脚本、依赖与 electron-builder 配置
```

## 3. 版本号管理

版本号遵循 SemVer，当前为 **1.0.0**；**[`package.json`](../package.json) 的 `version` 是唯一来源**。

| 消费位置 | 注入方式 |
| --- | --- |
| Electron 窗口 / 安装包元数据 | `app.getVersion()` 读取打包后的 `package.json`；`electron-builder` 将其写入 exe 版本资源 |
| 前端标题栏、欢迎页页脚、设置页初始值 | `vite.config.ts` 读取 `package.json.version`，通过 `define` 注入 `__APP_VERSION__`；`src/lib/version.ts` 导出 `APP_VERSION` |
| 后端 `/api/health`、`/api/status`、OpenAPI | Electron 启动 sidecar 时把 `app.getVersion()` 放进环境变量 `MIJIA_GLASS_VERSION`；`server/app/config.py` 读取并作为 `Settings.version` |
| 独立运行后端（不经 Electron） | 未设置 `MIJIA_GLASS_VERSION` 时回退到 `1.0.0`；需要覆盖时手动设置该环境变量 |

### 升级版本号

1. 修改 `package.json` 的 `version`（例如 `npm version patch --no-git-tag-version` 会同时更新 `package-lock.json`，或直接编辑为 `1.0.1`）；
2. 在 [`CHANGELOG.md`](../CHANGELOG.md) 添加对应版本条目，提交并推送；
3. 创建并推送同名标签：`git tag v1.0.1 && git push origin v1.0.1`；也可以手动运行 **Release Windows** 工作流；
4. 工作流会校验标签 `v<version>` 与 `package.json` 严格一致（见 `release.yml` 的 *Resolve and validate version* 步骤）；不一致会在构建前失败；
5. 构建后可以用 `npm run version:show` 查看版本，或对照 `release/SHA256SUMS.txt`。

> 版本发布后不要修改已推送标签指向的提交或复用版本号；需要修复时发布新的 patch 版本。

## 4. 与米家接口的衔接

后端使用固定版本 `mijiaAPI==5.0.0`，接入方式遵循[官方文档](https://mijia-api.do1e.com/guide/introduction)：

- **登录**：`mijiaAPI(auth.json)`，使用 `_get_qr_login_data()` 取得二维码登录数据，再用 `_complete_qr_login(login_data)` 在后台线程完成长轮询；二维码由 `qrcode` 在本地渲染成 SVG。登录成功后才把 staging 凭据原子替换到 `auth.json`。
- **家庭与设备**：`get_homes_list()`、`get_devices_list()`、`get_shared_devices_list()`；房间通过 `roomlist[].dids` 反查。
- **场景**：`get_scenes_list()`、`run_scene(scene_id, home_id)`。
- **设备控制**：根据设备的 `spec_type` 从 miot-spec.org 获取规格并缓存，解析可写属性与读数属性，再调用 `set_devices_prop` / 批量 `get_devices_prop`。
- **自动刷新**：真实模式默认每 30 秒在后台同步一次快照；设置中可改为 15 秒 / 1 分钟 / 2 分钟。演示模式不轮询。
- **设备洞察**：新增 `GET /api/devices/{id}/insights`；真实模式从 MIoT 属性 `electric-power` / `power-consumption` 读取当前功率与累计电量，并对 `energyKwh` / `temperature` / `humidity` 读数属性调用 `mijiaAPI.get_statistics`（用电 `stat_day_v3` 近 7 天；温湿度 `stat_hour_v3` 近 24 小时）。`value` 字符串通过 `ast.literal_eval` 安全解析。统计只对部分型号生效；无数据或失败时返回 `available=false` 与说明，保留当前读数，不伪造历史。

完整 HTTP 接口契约见 [`API_CONTRACT.md`](API_CONTRACT.md)，后端实现细节与设计取舍见 [`backend-notes.md`](backend-notes.md)。

### 真实模式当前边界（重要）

- **真实扫码登录的自动化验证仍受限**：本机自动化环境无法连接 `account.xiaomi.com`（直连或经系统代理均出现 TLS 握手失败 / 连接重置），QR 状态机与真实数据适配由构造数据的自动化测试覆盖。不过用户已在自己的桌面环境实际登录；本轮用运行中的真实账号快照与统计返回值核对了设备名称、读数与用电倍率（核对用的账号数据不写入仓库或自动化测试）。
- 真实设备的可调项取决于 `spec_type` 与 miot-spec.org 的属性定义。没有匹配到可写属性的设备会显示为只读/无控件，并在快照 `notices` 中说明。
- 全屋能耗看板仍为演示数据（`energy.available = false`），演示模式提供完整预览。单台设备历史只在统计口径确认后展示：目前收录 `cuco.plug.v3`（米家智能插座3）的日统计 ×0.01 kWh 换算；未收录型号不调用统计、不猜倍率。米家智能温湿度计3 mini 实测没有返回历史数据，只保留当前读数与说明。
- 真实设备的新增、删除、重命名、房间调整和场景编排仍需在米家 App 中完成。
- 真实快照/控制依赖 `mijiaAPI` 的同步 HTTP 调用（库无超时参数）；极慢网络下可能超过前端 25 秒请求超时，界面会提示失败并允许重试，不会丢失凭据。
- `mijiaAPI` 采用 GPL-3.0-or-later；发布包打包了该库，因此本项目整体按 GPL-3.0-or-later 发布。完整许可文本见 [`LICENSE`](../LICENSE)，版权与源码说明见 [`NOTICE`](../NOTICE)，第三方声明见 [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md)。
- GPL 合规要点：根目录 `LICENSE`（GPLv3 全文）、`NOTICE`、`THIRD_PARTY_NOTICES.md`；`package.json`/`package-lock.json` 的 `license` 字段；`build.extraResources` 将三份许可文件放入安装版/绿色版的 `resources/legal/`；Release 附带对应源码归档；设置页「关于流光」提供许可和源码链接。

## 4.1 界面文案与视觉规范（维护约定）

- 用户可见文案统一使用简体中文；只保留产品/协议专有名词（如 Windows、Liquid Glass、PM2.5）、标准单位（kWh、W、°C、%）与必要品牌署名，不再使用装饰性英文眉题或英文副标题。
- 设备/场景名称、分类、状态、能力标签、Toast、错误提示、空状态与 `aria-label` 均使用中文；不在产品界面显示原始 `model`、设备 `id`、代码字段或内部服务名（这些信息只保留在日志、接口与开发文档中）。
- 常用设备与设备列表共用 `src/components/DeviceCard.tsx`：统一的分类色玻璃底、颗粒与高光、环形进度表盘（适用时）、状态胶囊与开关/详情操作；禁止为某一页面单独复制另一套卡片样式。
- 设备详情使用增强后的 Liquid Glass 弹窗：`dim/tint/blur` 调高并用 `.device-dialog__panel` 的纸色底保证内容可读；历史数据区位于 `src/components/DeviceInsight.tsx`，与控件一起放在可滚动区域。
- 变更界面后至少检查晨光/暮色两套主题、1480×940 与 1180×760 两种窗口尺寸，并扫描页面 `innerText` 中的英文残留（标准单位除外）。

## 5. 构建与打包

```powershell
# 类型检查 + 前端生产构建（含 CSP 与相对资源路径 base: ./）
npm run build

# 后端打包成 server\dist\mijia-server.exe（首次会自动安装 PyInstaller）
npm run build:server

# 一次生成两个分发版本：NSIS 安装版 + 绿色解压版 ZIP + SHA256SUMS.txt
npm run dist

# 单独构建其中一个：
npm run dist:installer   # release\MiHomeGlass-<version>-Setup.exe + Green.zip
npm run pack && npm run green:zip   # 只生成 release\win-unpacked 与 MiHomeGlass-<version>-Green.zip

# 重新计算 release 中已有产物的校验值
npm run checksums
```

`npm run dist` 流程：`npm run build` → `npm run build:server` → `npm run setup:electron` → `electron-builder --win --publish never`（构建 `nsis` x64 安装版，并生成 `release\win-unpacked`）→ `node scripts/green-zip.mjs`（把 `win-unpacked` 里的文件打包成绿色解压版 ZIP）→ `node scripts/checksums.mjs`。`--publish never` 用来关闭 electron-builder 在标签构建时的隐式发布，GitHub Release 由后续的 `softprops/action-gh-release` 步骤统一负责。

| 文件 | 说明 |
| --- | --- |
| `release\MiHomeGlass-<version>-Setup.exe` | 安装版：NSIS 向导、可选目录、创建桌面/开始菜单快捷方式、可从「应用和功能」卸载 |
| `release\MiHomeGlass-<version>-Green.zip` | 绿色解压版：`win-unpacked` 内容打包成 ZIP；解压到任意文件夹后直接运行 `米家桌面 · 流光.exe`，不需安装，也不会每次自解压到临时目录 |
| `release\SHA256SUMS.txt` | Setup.exe、Green.zip（以及存在时的 Source.zip）的 SHA-256（`sha256sum` 格式） |
| `release\MiHomeGlass-<version>-Source.zip` | 发布工作流用 `git archive HEAD` 生成的对应源码归档（本地未提交时不会自动生成） |
| `release\win-unpacked\` | 构建安装版时生成的已展开程序目录（绿色 ZIP 的打包来源；也可用 `npm run pack` 直接生成） |

打包要点：

- `build.electronDist = "node_modules/electron/dist"`：使用本地已下载的 Electron，不从网络重复下载。Electron 45 的 npm 包不带二进制、也没有 postinstall，所以 `npm run dist*` / `pack` 会先执行 `npm run setup:electron`（即 `node node_modules/electron/install.js`）；GitHub Actions 同样通过 `npm run dist` 自动完成这一步。
- `build.win.signExecutable = false`：只跳过代码签名，保留图标与版本资源写入（`resedit`）。
- `build.npmRebuild = false` 且运行时依赖均为 devDependencies：应用运行时不需要 `node_modules`，`app.asar` 只包含 `dist/`、`electron/`、`package.json`（约 12 MB）。
- 前端 `vite.config.ts` 使用 `base: "./"`，否则 `loadFile` 加载的 `file://` 页面无法解析绝对资源路径。
- `vite.config.ts` 的 `productionCsp` 插件仅在构建时注入 CSP meta：`default-src self; script-src self; style-src self unsafe-inline; img-src self data: blob:; font-src self data:; connect-src self http://127.0.0.1:* ws://127.0.0.1:*` 等。
- 主进程从 `/api/health` 读取真实 uvicorn PID，退出时用 `taskkill /pid <pid> /T /F`（同步）终止启动进程树与健康检查报告的进程，避免 Windows 上 venv launcher / PyInstaller 子进程残留。
- 后端 exe 入口：`server\dist\mijia-server.exe --port <port> --data-dir <dir>`；Electron 启动时以随机空闲端口启动它并等待 `/api/health`。

### 绿色解压版与安装版行为

- 安装版使用 NSIS 非一键安装（`oneClick: false`, `perMachine: false`），允许更改安装目录，创建桌面与开始菜单快捷方式；静默安装参数 `/S /D=<目录>`，卸载 `/S`。
- 绿色解压版是一个 ZIP：把 `win-unpacked` 中的 Electron、后端 exe、`resources/legal/` 许可文件原样压缩。下载后完整解压到任意文件夹，双击 `米家桌面 · 流光.exe` 即可运行；不需要安装，也不会自解压到临时目录。
- 绿色版请从解压后的文件夹运行，不要只打开 ZIP 预览或复制单个 exe；自动启动依赖解压目录保持不变。用户数据（登录、设置）仍保存在 `%APPDATA%\米家桌面 · 流光`，不会随文件夹移动。

## 6. GitHub Actions 与发布

| 工作流 | 文件 | 触发 | 作用 |
| --- | --- | --- | --- |
| **CI** | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) | push 到任意分支、Pull Request | `windows-latest` 上安装依赖、运行后端测试、前端类型检查与生产构建 |
| **Release Windows** | [`.github/workflows/release.yml`](../.github/workflows/release.yml) | 推送 `v*` 标签、手动 `workflow_dispatch` | 校验版本 → 测试 → 构建安装版与绿色解压版 ZIP → 生成对应源码归档并重算校验 → 上传 Artifacts → 发布 GitHub Release |

### 触发一次发布

**方式 A：推送标签（推荐）**

```powershell
# 确认 package.json.version = 1.0.1，提交后：
git tag v1.0.1
git push origin v1.0.1
```

**方式 B：手动运行**

在 GitHub 仓库 **Actions → Release Windows → Run workflow** 选择分支运行。工作流读取 `package.json` 的版本号；标签 `v<version>` 不存在时，会在当前提交上创建该标签（`target_commitish: github.sha`），并创建或更新对应 Release。

运行完成后，在 **Releases** 页面可下载 `MiHomeGlass-<version>-Setup.exe`、`MiHomeGlass-<version>-Green.zip`（绿色解压版）、`MiHomeGlass-<version>-Source.zip`（对应源码）与 `SHA256SUMS.txt`；同一次构建的这四个文件也会保存在该次 Actions 运行的 **Artifacts** 中（保留 14 天）。源码归档在 `npm run dist` 之后由 `git archive HEAD` 生成并重新执行 `npm run checksums`。

Release 说明由 `npm run release:notes`（`scripts/release-notes.mjs`）自动生成：它读取 `CHANGELOG.md` 中与 `package.json` 版本相同的 `## [<version>]` 条目，写成 `.release-notes.md` 后由工作流以 `body_path` 发布，并附上下载表、源码归档说明、GPL-3.0-or-later 许可声明与校验文件说明。**发布前必须先在 CHANGELOG 写好该版本的简要更新介绍**；找不到对应条目时脚本会失败。

### 重新发布同一版本（仅用于纠错）

本次因许可从 MIT 更正为 GPL-3.0-or-later 且需重发 v1.0.0，允许删除旧 Release 与旧标签后重发同一版本；正常发布后不应再移动已发布的标签。

1. 确认 `package.json` 版本仍为 `1.0.0`，`CHANGELOG.md` 的 `## [1.0.0]` 已包含最终更新说明；
2. 提交并推送到 `main`；
3. 删除 GitHub 上的旧 Release（以及对应的 `v1.0.0` 标签）；本地 `git tag -f v1.0.0` 指向修正提交，再 `git push -f origin v1.0.0`；
4. 等待 **Release Windows** 成功，核对新 Release 含 Setup、Green.zip、Source.zip、SHA256SUMS.txt，正文含版本更新说明与 GPL 声明；解压绿色版后确认 `resources/legal/` 内许可文件存在，且能从解压后的 exe 启动应用。

README 顶部维护 CI、Release Windows、动态版本号（shields 读取 `package.json`）、最新 Release、License 与官方 DSH 徽章；DSH 徽章使用官方提供的 `powered_by-dsh` 图片，不自行改色或改文案。

### 权限与注意事项

- 发布步骤使用内置 `GITHUB_TOKEN`（工作流声明 `permissions: contents: write`），不需要额外 Secrets。
- 若发布时报 `403 Resource not accessible by integration`，到 **Settings → Actions → General → Workflow permissions** 选择 **Read and write permissions** 后重跑。
- 标签推送时标签必须与 `package.json` 版本一致（例如 `v1.0.1` ↔ `1.0.1`），否则工作流在构建前失败。
- 工作流只构建 x64 Windows 版本；未配置代码签名证书，资产是未签名构建。
- Runner 上使用 `setup-python` 的 3.12 与 `setup-node` 的 Node 24；`npm ci` 按 `package-lock.json` 安装依赖。

## 7. 测试与本地验收

```powershell
# 后端：149 项 pytest（演示模式、API 契约、设备洞察、真实适配纯函数、名称中文化、统计倍率核对、QR 状态机、spec 缓存、错误映射）
npm run test:server
# 或：server\.venv\Scripts\python.exe -m pytest server/tests -q

# 真实 uvicorn 进程 + curl 的端到端冒烟（临时目录 + 空闲端口，自动关停）
server\.venv\Scripts\python.exe server\tools\live_check.py

# 前端类型检查
npm run typecheck

# 查看 package.json 版本号
npm run version:show
```

本次交付在 Windows 上实际执行并通过的验证：

- 后端 `pytest`：**149 passed**（新增设备洞察、统计返回值解析与降级、名称中文化、环境读数过滤、`cuco.plug.v3` 0.01 kWh 倍率及未收录型号不猜测等用例）；`live_check.py`：全部通过（health → status → demo → snapshot → control → 校验错误 → scene → leave）。
- 浏览器端到端（真实后端 + Chromium）：进入演示、卡片开关、滑块目标温度、空调模式下拉与风速分段、场景执行、搜索/房间筛选、离线设备提示、收藏、家庭切换、主题切换；无页面异常。
- Electron 开发模式与生产构建冒烟：真实窗口、preload 桥、spawn sidecar、进入演示、Liquid Glass canvas 渲染、CSP 生效；关闭窗口后 sidecar 正常结束、无残留进程。
- NSIS 安装版：静默安装到临时目录 → 启动已安装程序（`isPackaged=true`、后端来自 `resources/backend/mijia-server.exe`、进入演示、窗口最大化/还原）→ 静默卸载，目录与快捷方式清理干净，退出码均为 0。
- 绿色解压版：把 `Green.zip` 解压到新文件夹 → 启动 `米家桌面 · 流光.exe`，确认 `resources/legal/` 许可文件存在、标题栏与 `/api/health.version` 均为 `1.0.0`、进入演示与设置页正常 → 关闭窗口后退出码 0、无残留后端。
- 设备洞察：演示插座/开关返回 7 日用电与当前功率，关闭后当前功率归零且历史保留；温湿度计返回 24 小时温湿度序列；普通灯具给出缺省说明；未知设备 404。
- 视觉回归：晨光/暮色两套主题下检查概览、设备、场景、能耗、设置与设备详情；1480×940 与 1180×760 无横向溢出；设备详情弹窗不透明可读；页面与弹窗中的装饰性英文、原始设备型号与设备 ID 已清除。
- 前端 `typecheck` 通过；后端测试 149 passed。
- 真实账号核对（2026-12-15）：运行中应用返回的 `cuco.plug.v3` 原始日统计 23/28/22/70/31/25/7 与周合计 206，按 0.01 换算为 0.23/0.28/0.22/0.70/0.31/0.25/0.07 kWh、周合计 2.06 kWh；`power-consumption` 原始值 1 不再当作 1.0 kWh；插座自检 38°C 不再当室温；官方英文产品名转为中文且保留编号；`xiaomi.sensor_ht.mini` 无历史返回时只显示当前读数。
- 刷新与去重回归：Playwright 验证同步后 `rise-in` 重播事件为 0、卡片 DOM 不重建；卡片正文中主读数只出现一次（无重复数字表盘/重复图标）；真实数据模拟视图中插座对话顶部只显示一次 2 W、洞察区只显示七日合计 2.06 kWh 与每日柱状；温湿度计不再出现“过去 24 小时”假图表。
- 重建打包后的真实账号冒烟（2026-12-15）：启动 `release\win-unpacked\米家桌面 · 流光.exe`（使用本机已有登录），设备列表显示「米家智能插座3」「米家智能温湿度计3 mini / 2 / 3」「米家口袋照片打印机Pro」等中文名；插座详情读到当前功率 2 W、七日合计 2.06 kWh、每日 0.23/0.28/0.22/0.70/0.31/0.25/0.07，不再出现 206 或 1.0 kWh；退出码 0、无残留进程。
- GPL 合规打包冒烟：启动 `release\win-unpacked\米家桌面 · 流光.exe`，进入演示并打开设置页；关于区显示「GPL-3.0-or-later 许可」「源代码」链接，应用退出码 0 且无残留进程；`resources/legal/` 中存在 `LICENSE`（GPLv3 全文）、`NOTICE`、`THIRD_PARTY_NOTICES.md`。

### 发布产物与校验

发布产物、版本更新说明与 SHA-256 以 GitHub Release 及其附带的 `SHA256SUMS.txt` 为准。本文不再保存某次本地构建的哈希或临时编译记录，避免与正式发布资产混淆。发布工作流通过 `git archive HEAD` 重新生成对应源码归档；每次重新构建的哈希可能不同。

## 8. 开发故障排查

### `npm run dist` 提示缺少后端 exe

先执行 `npm run build:server`，确认 `server\dist\mijia-server.exe` 存在；或直接执行 `npm run dist`（包含该步骤）。

### electron-builder 报 `EBUSY: resource busy or locked ... app.asar`

`release\win-unpacked\米家桌面 · 流光.exe` 正在运行并占用了 `app.asar`。关闭正在运行的米家桌面后再打包。

### 构建时 Electron 二进制下载失败

Electron 45 的 npm 包不含二进制，需要显式执行 `npm run setup:electron`。如果下载失败，设置镜像后重试：`$env:ELECTRON_MIRROR="https://npmmirror.com/mirrors/electron/"; npm run setup:electron`。

### `npm run dist` 首次构建很慢或需要联网

PyInstaller 首次会安装，electron-builder 首次可能需要下载 NSIS / winCodeSign 等构建工具到本机缓存（`%LOCALAPPDATA%\electron-builder\Cache`）；应用依赖的 Electron 已由 npm 安装，不会重复下载。

### 页面白屏（生产构建）

检查 `dist/index.html` 中的资源路径是否以 `./assets/` 开头（`vite.config.ts` 必须保留 `base: "./"`）；并确认 `dist` 与 `electron` 均包含在 electron-builder 的 `files` 中。

### 测试外部网络

本机的系统代理（如 Clash）可能让 `account.xiaomi.com` 的 TLS 握手失败；这是环境网络问题，不是后端逻辑。可分别测试直连与系统代理，或在能正常打开米家 App 的网络环境中验证真实扫码。

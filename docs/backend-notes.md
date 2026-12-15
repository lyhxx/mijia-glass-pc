# 后端说明（米家桌面 · 流光）

本文件记录 `server/` 下 FastAPI 本地后端的启动方式、文件结构、关键设计取舍、测试方式，
以及哪些真实账号路径**只由 mock 单测覆盖**。接口契约以 `docs/API_CONTRACT.md` 为准。

## 1. 启动

```powershell
cd mijia-glass-pc
server\.venv\Scripts\python.exe server\run.py --port 8765 --data-dir <data-dir> [--demo]
```

- 只监听 `127.0.0.1`（`uvicorn.run(app, host="127.0.0.1", port=...)`，无 reload、无多 worker）。
- `--port` 默认 8765（或用环境变量 `MIJIA_GLASS_PORT`）；`--data-dir` 省略时的默认值依次为
  `MIJIA_GLASS_DATA_DIR` → `%LOCALAPPDATA%\mijia-glass-pc`（Linux 为 `$XDG_DATA_HOME/mijia-glass-pc`）。
  Electron 的 `electron/main.cjs` 每次都会显式传 `--port <空闲端口> --data-dir <userData>/data` 并设置 `MIJIA_GLASS_DATA_DIR`。
- `npm run dev:api`（`scripts/dev-api.mjs`）使用 8765 与仓库内 `.data/dev`（由脚本显式指定）。
- `--demo`：启动即处于 demo（不读取 auth.json、不探测账号、不访问网络）；之后仍可 `POST /api/session/leave` 回到 welcome。
- 安装依赖：`server\.venv\Scripts\python.exe -m pip install -r server\requirements-dev.txt`
  （运行依赖在 `requirements.txt`；测试额外需要 pytest、httpx）。本次验证版本：Python 3.12.12、mijiaAPI 5.0.0、
  fastapi 0.168.1、uvicorn 0.57.0、pydantic 2.14.4、qrcode 8.2、requests 2.34.2、pytest 9.2.0、httpx 0.29.0。
- 所有日志（uvicorn 访问日志除外）只记录异常类名 / 方法 / 路径，不记录请求体、凭据、`loginUrl`、cookie、passToken。

### data-dir 布局（全部在 `--data-dir` 内，不写仓库/用户主目录）

| 路径 | 说明 |
| --- | --- |
| `auth.json` | mijiaAPI 5.0.0 的认证数据（QR 成功后由服务原子写入；logout 删除）；`auth_data_path` 即此文件 |
| `spec-cache/<slug>-<sha1前12位>.json` | miot-spec 原始 JSON，外层 `{"spec_type","fetchedAt","data"}`；TTL 24h |
| `qr-staging/<sessionId>/auth.json` | QR 登录长轮询的瞬时 staging auth 文件；会话结束/服务启动时清理，不残留 |

## 2. 文件

| 文件 | 作用 |
| --- | --- |
| `server/run.py` | 入口：argparse（`--port` / `--data-dir` / `--demo`）→ `create_app` → `uvicorn.run` |
| `server/app/config.py` | 版本 1.0.0、默认端口、超时/批量/并发上限、`Settings`、默认数据目录 |
| `server/app/errors.py` | `ApiError(status_code, code, message)` 与契约列出的错误码构造函数 |
| `server/app/models.py` | Pydantic 契约模型（camelCase；`range/options/shared` 为 None 时省略，`account/previousKwh` 的 null 保留） |
| `server/app/capabilities.py` | 能力校验（boolean/range/enum 严格类型+范围+步进）、中文控制成功文案、默认范围/单位 |
| `server/app/demo_data.py` | 演示种子数据（2 家庭 / 20 设备 / 7 场景 / 能耗 / 设备用电与温湿度历史）与 `DemoStore` 内存状态机 |
| `server/app/mijia_adapter.py` | 纯函数适配层：分类、场景 kind、spec 解析、读数回填、写值转换、家庭/场景/能耗组织 |
| `server/app/spec_client.py` | miot-spec 抓取 + 磁盘缓存：`requests.get(timeout≤8)`、并发≤4、TTL 24h、失败负缓存 60s、原子写 |
| `server/app/mijia_service.py` | `BackendService`：模式/凭据状态、启动探测、真实快照与 15s 缓存、控制、场景、QR 状态机、演示委托、串行锁 |
| `server/app/main.py` | `create_app(settings, ...)`：路由、CORS、`ApiError`/422/404/405/500 统一错误处理、OpenAPI 模型 |
| `server/app/timeutil.py` | UTC ISO 时间 |
| `server/tests/` | pytest：`helpers.py` 提供 fake mijiaAPI / fake spec client / 构造 spec / fake clock；6 个测试文件 |
| `server/tools/live_check.py` | 真实进程验收脚本：临时 data-dir + uvicorn + curl 走一轮 demo 流程并可靠关停 |
| `server/requirements.txt` / `requirements-dev.txt` / `pytest.ini` | 依赖与 pytest 配置（`pythonpath = .`、`testpaths = tests`） |

## 3. 状态机与 `authenticated` 语义（已与 lead 确认）

- `mode`: `welcome` / `real` / `demo`，进程内唯一。
- `authenticated` 表示“**真实米家凭据当前可用**”：
  - `real`：`true`，`account` 为真实账号（`auth_data` 的 nickname/userName/…，缺省 `"米家用户"`；userId 取 userId/cUserId）。
  - `welcome` 且凭据仍有效（例如 `real` 调 `/api/session/leave`）：`true`，`account` 保留真实账号。
  - `welcome` 且无/失效凭据：`false`，`account=null`。
  - `demo`：恒为 `false`，`account={"nickname":"林逸","userId":"demo"}`；前端只依赖 `mode` 与 `account`。
- 启动（非 `--demo`）：`auth.json` 存在且能解析 → `mijiaAPI(auth.json)`，在 daemon 线程里探测 `api.available`，
  主线程最多等 6s（`AVAILABLE_PROBE_TIMEOUT_SECONDS`）：完成且为真 → `real`；为假 → `welcome`；
  超时 → 先 `welcome`，若探测稍后成功且用户没有做任何切换（epoch 未变）会自动转 `real`。
- `POST /api/demo/enter`：从非 demo 进入时重置演示状态；已经是 demo 时幂等且**不重置**（不丢用户刚改的状态）；
  离开 demo（leave/logout）后演示状态 reset。切入 demo 会取消还在 waiting 的 QR 会话。
- `POST /api/session/leave`：demo → welcome；real → welcome 但保留凭据（`authenticated=true`、`account` 保留）；
  welcome 下是幂等 no-op。离开 real 会清快照缓存并取消 waiting 的 QR 会话。
- 从 welcome 用已保存凭据回到 real 的路径：`POST /api/auth/qr` → 内部 `_get_qr_login_data()` 返回 `refreshed=True` →
  直接 `authenticated`，无 `sessionId`。
- `POST /api/auth/logout`：删除 `auth.json`、丢弃 api 实例/auth_data、清快照缓存与设备能力映射、取消 waiting QR、
  模式 → welcome；demo 下调用同样回 welcome。
- 真实模式下认证失效（`LoginError`，或 `APIError` code ∈ {-10020, -10030}，或快照缓存命中时 `api.available` 为 false）：
  `authenticated=false`、`mode=welcome`（**不删除 auth.json**，之后 QR 的 refreshed 路径可恢复），清缓存并返回 `401 AUTH_REQUIRED`。
- 其它网络/解析错误：`502 MIJIA_ERROR`，模式保持 `real`，不把用户踢到欢迎页。
- `GET /api/status` 本身不做网络探测（避免轮询时产生请求/延迟）；模式变化来自启动探测，以及 snapshot/control/scene 的失败判定。

### 统一错误结构

所有非 2xx 响应均为 `{"error":{"code":"...","message":"中文说明"}}` 且 `Content-Type: application/json`。

| HTTP | code | 触发 |
| --- | --- | --- |
| 400 | `CAPABILITY_UNSUPPORTED` | 设备没有该 capability、capability `writable=false`、或设备没有可用规格 |
| 401 | `AUTH_REQUIRED` | 真实凭据失效（见上）；任何模式下都不会由 demo 触发 |
| 404 | `DEVICE_NOT_FOUND` / `SCENE_NOT_FOUND` / `QR_SESSION_NOT_FOUND` / `NOT_FOUND` | 未知设备 / 场景 / QR 会话 / 未知路由 |
| 405 | `METHOD_NOT_ALLOWED` | 方法不允许 |
| 409 | `NO_ACTIVE_SESSION` | welcome 下访问 snapshot / control / scene；`DEVICE_OFFLINE` |
| 422 | `INVALID_VALUE` | 类型/范围/步进/枚举非法；请求体缺失/不合法（FastAPI 校验错误也统一为此） |
| 500 | `INTERNAL_ERROR` | 未处理异常（只记异常类型与路径，不返回堆栈/异常文本） |
| 502 | `MIJIA_ERROR` / `SCENE_FAILED` / `QR_FAILED` | 米家接口/网络/解析失败、场景返回 False、获取 QR 数据失败 |

成功响应使用 Pydantic `response_model` 序列化；`Capability.range/options` 与 `Device.shared` 为 None 时字段缺省（不是 null），
`StatusResponse.account` 与 `EnergySummary.previousKwh` 的 null 保留。

## 4. QR 登录状态机

- `POST /api/auth/qr`：主 api 实例（`_ensure_api_locked`：无 auth 时也会用 `mijiaAPI(auth.json)` 建空 auth_data 实例）上
  调用 `_get_qr_login_data()`（在服务锁内，短请求）。
  - `refreshed=True`：`_mark_authenticated_locked`（mode=real、account 刷新、清缓存），返回
    `{sessionId:null,status:"authenticated",qrSvg:null,message:...,expiresInSeconds:0}`，不建线程。
  - 否则从 `loginUrl` 用 `qrcode`（`SvgPathFillImage`，白底、box_size 10、border 2、纠错 M）本地生成**完整 SVG 字符串**；
    建会话 `uuid4().hex`、`expires_at=now+120s`、启动 daemon 线程 `_qr_worker`。
- 同一时刻只保留一个 `waiting` 会话：重复 `POST /api/auth/qr` 若当前会话仍 waiting，返回**同一个 sessionId/同一个 qrSvg**，
  `expiresInSeconds` 为剩余整秒数（ceil），不会再次调用 `_get_qr_login_data`。
- `GET /api/auth/qr/{id}`：每次先做惰性过期（`now >= expires_at` → `expired`），返回 `{status,message}`；未知 → 404。
- 后台线程：在 `data-dir/qr-staging/<sessionId>/auth.json` 上新建 staging `mijiaAPI` 实例（把主 api 的 `auth_data` 浅拷贝进去，
  保留 ua/deviceId 等客户端标识），调用 `_complete_qr_login(login_data)` 长轮询；**等待期间不持有服务锁**。成功后：
  1. 加锁、惰性过期；校验该 session 仍是 `waiting`、仍是 `_qr_current_id`、未过期、服务未关闭；任何一项不满足 → 丢弃（不写 auth、不改模式）；
  2. 校验 staging auth 含 `{ua,ssecurity,userId,cUserId,serviceToken}`（与 `mijiaAPI.available` 的要求一致）；
  3. `os.replace(staging_auth, data-dir/auth.json)` 原子替换；
  4. 新 `mijiaAPI(auth.json)` 实例替换主 api，`account` 刷新，`authenticated=true`、`mode=real`、清快照缓存/设备规格映射，
     会话 → `authenticated`（message 登录成功），清 `login_data` 与内存里的 `qrSvg`。
- 失败（任何异常）：`_expire_qr_locked` 后若仍 waiting → `failed` + 中文 message（超时/超时类 → “登录超时，请重新获取二维码”；
  其余 → “登录失败，请重新获取二维码后再试”）；异常文本、URL 一律不进入 message/log（日志只记类名）。
- “旧会话”的成功不影响当前模式：过期、被新会话替换、logout、enter_demo、leave_real、shutdown 都会让旧会话失效并取消；
  后台线程随后即使成功也会被第 1 步的校验丢弃。
- 生命周期：waiting 会话被 logout / enter_demo / leave(real) / shutdown 取消 → `failed` + 取消 message；终态会话在 `expires_at + 1h` 后从内存清理。
- `login_data`（含 loginUrl/lp）只保存在内存会话对象中，终态即清空；响应与日志从不出现 loginUrl/passToken/cookie；
  QR 图形只以编码后的 SVG 形式返回。`qrSvg` 仅在 waiting 时非空。
- 离开 real 后 `authenticated=true` 的凭据仍保留；只有 QR 成功、logout 或认证失败改变认证状态。

## 5. 真实模式适配

拉取顺序（全部在服务 `RLock` 内，串行）：`get_homes_list()` → `get_devices_list()` → `get_shared_devices_list()` → `get_scenes_list()`。

- 房间归属：由 `home.roomlist[].dids` 反查；未命中 → `roomId="<homeId>:unassigned"`、`roomName="未分配"`；
  共享设备固定 `homeId="shared"`、`homeName="共享设备"`、`roomId="shared:unassigned"`、`shared=true`（自有设备不带 `shared` 字段）。
- 去重：按 did，先自有后共享；共享里重复的自有 did 被丢弃。未在 homes 里的 home_id → `homeName="未知家庭"`，不计入任何 Home。
- Home/房间计数由规范化后的设备统计（含 0 设备的房间；共享设备不产生 Home、但计入 summary.deviceCount）。
  注意 h1 的未分配设备计入 `h1.deviceCount` 但不进任何 `Room.deviceCount`（因此 room counts 之和可小于 home.deviceCount）。
- 分类：`spec_type` 的 `device:<type>` 段优先（`air-purifier`→purifier 等映射 + 关键词兜底），其次 model 关键词，最后 `other`。
- 场景：`get_scenes_list()` → `{id: scene_id, name, homeId, homeName, kind}`；kind 按名称关键词（晨/早/morning… → morning，
  离家/away… → away，观影/movie… → movie，专注/work… → focus，晚安/sleep… → night，回家/home、庭院/garden）；无匹配 → `automation`。
  homeName 用 homes 的 id→name 对齐，找不到 → `"未知家庭"`。
- 全屋 `energy` 汇总仍恒为契约空结构（available:false、totalKwh:0、previousKwh:null、daily/breakdown []、固定 insight），因为米家没有全家桶能耗汇总接口；单台设备的用电与温湿度历史由 `GET /api/devices/{id}/insights` 读取：用电只对已核对统计口径的型号调用 `api.get_statistics`，温湿度则从环境读数属性读取并尽力统计（见下）。
- `notices` 顺序：共享设备失败 → 场景失败 → 设备条目格式异常 → 缺规格 → 规格不可用 → 状态批次失败；成功时为空数组。
- shared / scenes 获取失败（非认证异常）→ 空列表 + notice 降级，不拖垮快照；认证类异常 → 401。

### 规格（miot-spec.org）

- 只对去重后的 `spec_type` 批量 `SpecClient.get_many()`；URL `https://miot-spec.org/miot-spec-v2/instance?type=<spec_type>`，
  `requests.get(..., timeout=min(timeout, 8.0))`；线程池并发上限 4；不调用原库无超时的 `get_device_info()`。
- 缓存文件 TTL 24h（`fetchedAt` 用写入时刻的墙钟；`now - fetchedAt >= ttl` 才重抓）；失败不落缓存，只做 60s 负缓存避免快照反复等超时；
  缓存损坏/结构不对 → 忽略并重抓；写入用临时文件 + `os.replace`。
- 解析 `services[].properties[]`：属性 type 第 4 段（`urn:miot-spec-v2:property:<suffix>:...`）。
  - 能力：`on→power`、`brightness→brightness`、`color-temperature→colorTemp`、`target-temperature→targetTemp`、`mode→mode`、
    `fan-level`/`fan-speed→fanSpeed`、`target-position→position`、`target-humidity→humidity`、`volume→volume`、`speed→speed`。
  - 读数：`temperature→temperature`、`relative-humidity`/`humidity→humidity`、`pm2.5-density`/`pm25-density→pm25`、`battery-level→battery`、`electric-power→powerW`。温湿度 / PM2.5 只接受环境类服务（`environment`、`temperature`、`humidity`、`sensor`、`air-quality` 等），忽略例如 `on-off-count` 的自检温度。`power-consumption` / `electric-energy` **不再**通用映射为 `energyKwh`，避免型号间的 0.01 / 1 / 1e-6 等倍率被忽略。
  - **主服务优先**：service 的 type 段与 spec 顶层 type 的 device 段同名 → 先处理；再处理其它；跳过 `device-information` 与
    `indicator-light`（否则指示灯的 on 会覆盖主灯）。同一能力键只取第一个匹配；同一 state 键的读数优先级低于能力（加湿器 target-humidity 胜过环境湿度）。
  - capability：有 `value-list` 或属于 `mode/fanSpeed/speed` → enum；`power` 强制 boolean；`format bool` → boolean；其余 → range（
    `value-range` 缺失时用 `DEFAULT_RANGES`：brightness 0–100/1、colorTemp 2700–6500/100、targetTemp 16–30/0.5、position 0–100/1、
    humidity 30–80/1、volume 0–100/1、speed 0–100/1；`value-range` 非法/缺步进时各自兜底，缺 value-list 的 mode/fanSpeed/speed 直接不暴露）。
  - `writable = "write" in access`；**只读但属于映射表的属性也列为 capability（writable=false）**（lead 确认；前端只渲染 writable=true，
    控制 writable=false → 400 CAPABILITY_UNSUPPORTED）。写权限但没有读权限的属性也是 capability，但不会进入读数查询（state 里没有该键）。
  - options：`value` 是原始值的稳定字符串令牌（2.0→"2"），label 优先 `comment`（中文）再 `description`；写回时用令牌反查原始枚举值。
  - range：min/max/step 用 spec 数值；unit `percentage→%`、`kelvin→K`、`celsius→℃`（无则按能力默认；volume/position 用 `%`）。
  - 解析失败/规格获取失败 → 该设备 capabilities=[]、state={}，仍列出设备，notice 汇总台数。

### 读数 / 批量 / 缓存

- 只对 online 且解析出 spec 的设备查询；查询项 = 该 spec 所有可读的 capability 属性 + 读数属性（去重前按 read_props 顺序）；
  按 `PROP_BATCH_SIZE=50` 分批调用 `get_devices_prop([{did,siid,piid},...])`。
- 结果按 `(did,siid,piid)` 回填；单条 `code!=0` 或值类型转换失败只跳过该字段；整批异常（非认证）→ 该批跳过 + notice；
  认证类异常（LoginError / 认证 APIError）在任一批次出现 → 整个快照 401（不会静默降级）。
- `state` 值：boolean → bool；enum → option token 字符串（2.0→"2"）；range/读数 → 数值；数值字符串也会解析为数值。
  离线设备 state={}（capabilities 保留）。
- 15 秒快照缓存（`time.monotonic`，测试用注入 clock）；`refresh=true` 强制重建。**缓存命中时仍调用 `api.available`** 做失效检查：
  为 false → 清缓存、`authenticated=false`、mode=welcome、401 AUTH_REQUIRED（不删 auth.json）。
- 控制成功：直接更新缓存中该设备的 `state[capability]`（不重读）；真实场景成功后清空快照缓存（下次重读最新状态）。

### 设备洞察（用电 / 温湿度历史）

- `GET /api/devices/{id}/insights`：demo 从 `DemoStore.device_insight()` 返回预置数据；real 由 `BackendService.get_device_insight()` 在服务锁内构造（必要时先刷新快照）。
- 当前读数：`powerW`（W）来自 MIoT 属性 `electric-power`。`power-consumption` 的原始值可能以 0.01 kWh 为单位（`cuco.plug.v3` 官方规格即如此），不再直接写入 `state.energyKwh`；真实快照的 `totalKwh` 暂为 `null`，避免展示未经核对的累计值。
- 用电历史只对 `ENERGY_STAT_PROFILES` 中已核对口径的型号调用 `api.get_statistics({did, key, data_type, limit, time_start, time_end})`。当前收录：`cuco.plug.v3`（米家智能插座3）→ `key="11.1"`、`data_type="stat_day_v3"`、原始值 × **0.01** = kWh，limit 7、时间窗口近 7 天；按 `YYYY-MM-DD` 聚合并按时间升序，`todayKwh` 取最后一天、`weekKwh` 为七日求和、`daily[].kwh` 为换算后的日值。换算依据：官方规格写明耗电量单位 0.01 kWh，米家插座3 插件按 `stat_day_v3 原始值 × 0.01` 计算日电量。
- 未收录的插座/开关不调用统计、不猜测倍率：返回 `energy.available=false`、`totalKwh=null`（有则保留 `currentPowerW`），`message` 说明“该型号的用电统计口径尚未核对，暂不展示历史用电量”。
- 温湿度：对 `ParsedSpec.read_props` 中环境服务来源的 `is_readout=True` 温度 / 湿度绑定调用 `api.get_statistics`，`data_type="stat_hour_v3"`、limit 24、时间窗口近 24 小时；label 为本地 `HH:MM`；当前值优先用实时 state。接口返回空或失败时 `available=false`、`points=[]`，保留 `current` 与说明。
- `parse_statistics_entries()` 用 `ast.literal_eval`（绝不用 eval）安全解析 `value`（如 `"[48.476]"`），丢弃无效项并按时间升序去重；字段名注释称 `time` 为时间戳（秒）。
- 空结果、无 `get_statistics` 方法或普通异常时：仍返回 200，对应 `available=false`、`points/daily=[]`、保留当前读数与中文 `message`；认证类异常仍按 401 AUTH_REQUIRED。
- **真实账号核对（2026-12-15，用户运行中的账号）**：米家智能插座3（`cuco.plug.v3`）的 stat_day_v3 原始日值 23 / 28 / 22 / 70 / 31 / 25 / 7 与周合计 206，按 0.01 换算为 0.23 / 0.28 / 0.22 / 0.70 / 0.31 / 0.25 / 0.07 kWh，七日合计 2.06 kWh；`power-consumption` 原始值 1 不再显示成 1.0 kWh。米家智能温湿度计3 mini（`xiaomi.sensor_ht.mini`）的统计接口没有返回历史数据，页面只显示当前读数；插座 `on-off-count` 的 38°C 自检温度不再被当作室内温度。
- 自动化测试使用 `FakeMijiaAPI.get_statistics` 覆盖温湿度 key、真实换算倍率、未知型号不调用、统计失败降级；上述真实账号核对结果来自运行中的应用，不写入自动化测试或仓库。

### 控制（真实）

1. 从缓存快照找设备；没有缓存（或缓存里没有该设备）→ 先构建一次快照再找；仍没有 → 404 DEVICE_NOT_FOUND。
2. 校验顺序：capability 存在（400）→ writable（400）→ 值校验（422；类型严格：布尔必须 JSON true/false，数值不能是字符串/布尔/NaN/Inf，
   范围含边界、步进 1e-6 容差；枚举必须是 option token 字符串）→ 设备在线（409 DEVICE_OFFLINE）。
3. 查 `_device_specs[did].control_props[capability]` 得到 siid/piid；`raw_value_for_write`：bool→bool（int 格式为 1/0），
   enum token→原始枚举值，range→int(round)/float。
4. `api.set_devices_prop({did,siid,piid,value})`；单条结果 code ∈ {0,1} 视为成功（1 为网关已接收）；否则 502 MIJIA_ERROR（message 里带设备返回的中文错误，缺省“设备没有响应，请稍后重试”）。
   LoginError / 认证 APIError → 401；其它 APIError / requests 异常 → 502 MIJIA_ERROR，模式不变。
5. 成功后更新 state 并生成中文 message（“已调至 60%”“色温已调至 3800K”“温度已调至 24.5℃”“开合度已调至 72%”“模式已切换为制冷”“已开启/已关闭”等）。

### 场景（真实）

- 场景 home_id 来自缓存快照里的 `scenes`；缓存里没有 → 调用 `get_scenes_list()` 按 scene_id 查。仍没有 → 404 SCENE_NOT_FOUND。
- `api.run_scene(scene_id, home_id)`；返回 False → 502 SCENE_FAILED；异常映射同控制。成功后清快照缓存，返回 `{ok:true,message:"场景已执行"}`。

### 并发 / 锁

- 一个 `threading.RLock` 保护模式、api 实例、account、快照缓存、设备规格映射、QR 会话与当前 QR id。
- 主 api 的所有调用（快照/读数/控制/场景/QR 起始/available 探测后的状态更新）都在锁内串行；有单测用 4 个并发 `refresh=true` 快照 +
  慢 `get_homes_list` 证明同一时刻最多 1 个主 api 调用在途。
- 例外：QR 长轮询的 staging api 在独立线程里并发等待（但它是独立实例 + staging auth 文件，不写主 auth；成功后在锁内校验并原子提交）。
- 备注：同步路由用 FastAPI 的线程池执行，不阻塞事件循环；`/api/health` 不取锁。

## 6. 演示数据（`--demo` / `POST /api/demo/enter`）

- 家庭 1「云栖公寓」：7 房间（客厅/主卧/书房/次卧/厨房/阳台/玄关）、17 台设备、16 在线；
  「客厅吊灯」初始 power=true / brightness=68 / colorTemp=3800 / temperature=24.6 / humidity=52 / pm25=12；
  「客厅空调」24 / cool / auto；「无雾加湿器」humidity=55 / mode=auto；「扫拖机器人」battery=78、无 capability；
  「厨房温湿度计」在线传感器（temperature=26.1、humidity=58、battery=18）；「玄关感应灯」在线（power/brightness+battery）；
  「小爱音箱」volume=35；「玄关墙壁开关」category=switch、powerW=24.8、energyKwh=42.35；「书房智能插座」powerW=86.5、energyKwh=128.6。**离线设备是「次卧吸顶灯」**（带 power/brightness/colorTemp，便于演示离线禁用与 409 DEVICE_OFFLINE）；
  这是契约“可让 1 台次要传感器离线”的可选建议的变体：离线设备仍有能力，演示错误码更完整；厨房传感器保持在线读数。
- 家庭 2「湖畔小院」：3 房间（庭院/客厅/门廊）、3 台设备（庭院灯、客厅空调、安防摄像头）。
- 合计 20 设备 / 19 在线 / 10 房间 / 7 场景（晨起 morning、回家 home、观影 movie、专注 focus、晚安 sleep、离家 away、庭院晚风 garden）。
- 场景效果只引用存在的设备与可写能力（单测静态校验）；每个场景从初始状态都能改变至少一台设备，顺序执行 7 个场景每一步也都有变化；
  观影模式可验证：客厅吊灯 brightness=18、南向纱帘 position=0、小爱音箱 volume=55、落地阅读灯 power=true；庭院晚风可验证庭院灯 100、湖畔空调 24 开机。
- 能耗：totalKwh 42.8、previousKwh 48.6、unit kWh；7 天 daily 的 kwh 之和 = 42.8，7 项 breakdown 之和 = 42.8；
  daily 日期以今天为最后一天往前 7 天（相对今天动态生成，label=周几），insight 固定中文；`generatedAt` 每次动态 UTC ISO。
- 设备洞察：`DEMO_DEVICE_ENERGY` 为书房智能插座（7 日合计 3.1 kWh、今日 0.49、累计 128.6）与玄关墙壁开关（7 日合计 1.68 kWh、今日 0.29、累计 42.35）提供每日数据；关闭设备后 `currentPowerW` 归零但历史保留。厨房温湿度计生成 24 小时温度/湿度序列（最后一点等于当前温度 26.1 / 湿度 58）。无计量/环境能力的设备返回 available=false 与说明。
- 状态不变量（单测）：state 的键 ⊆ 能力键 ∪ {temperature,humidity,pm25,battery,powerW,energyKwh}；在线设备每个能力键都有 state；
  enum state 值必为 option.value 字符串；range state 值在范围内且符合步进；boolean→bool；读数→数值；能力范围符合契约语义约束。
  `humidity` 键在加湿器上是目标湿度（能力），在传感器上是读数（读数键与能力键同名时能力优先）。
- DemoStore 线程安全；`snapshot()` 返回深拷贝（改返回值不影响 store）；`control` 返回的 device 也是副本；重新进入 demo 会恢复初始状态（见第 3 节）。

## 7. 测试

```powershell
cd mijia-glass-pc
server\.venv\Scripts\python.exe -m pytest server/tests -q
# 或 npm run test:server
```

**2026-12-15 结果：149 passed（约 3.0s）**。分布：

| 文件 | 数量 | 覆盖 |
| --- | --- | --- |
| `tests/test_demo_data.py` | 41 | 演示目录/房间/设备/场景结构；state 与能力不变量；每个类型控制与文案；参数化非法值（越界、步进、类型、NaN/Inf/超大数）；离线/不支持/未知设备；7 场景效果静态校验+逐个/顺序状态变化；能耗自洽与日期相对今天；快照深拷贝、reset |
| `tests/test_api_demo.py` | 14 | health；welcome status；welcome 下 snapshot/control/scene 409；demo enter/snapshot 字段与可选字段省略；HTTP 控制；422/400/409/404 错误结构；请求体校验错误统一 422 INVALID_VALUE；场景；leave 后重进 reset；404/405；CORS 头与预检；未处理异常统一 500 且不泄漏文本；设备洞察（welcome 409、未知设备 404、插座/开关用电、温湿度 24h 历史、普通灯具说明） |
| `tests/test_mijia_adapter.py` | 34 | 类型段/分类（spec_type 优先、model 关键词、other）；场景 kind；light/AC/sensor/只读/写-only spec 解析；主服务优先、indicator-light 跳过、重复键；mode 无 value-list 跳过；range 兜底；options token/label；读数回填与单条失败；humidity 能力优先；读值/写值转换；room index；homes/scenes/energy/account；statistics 返回值解析；electric-power 实时功率映射；原始用电读数不再直接映射；环境读数过滤自检温度；设备英文官方名中文化（含编号/自定义名保留） |
| `tests/test_qr.py` | 15 | 开始 QR（waiting、完整 SVG、120s、无明文 loginUrl/secret）；重复 POST 同一会话；未知 404；成功提交 auth → real/account/清缓存/staging 清理；失败（LoginError/连接错误/超时）；过期后迟到的成功不影响模式；过期后新会话；refreshed=True 无会话；demo 中 refreshed 切 real；logout 取消 waiting；enter_demo 取消 waiting + 迟到成功被忽略；取得 QR 数据失败 502 QR_FAILED；认证数据不完整 failed 不提交；两会话不可并存 |
| `tests/test_real_service.py` | 31 | 启动 real/welcome/损坏 auth/--demo 不探测；真实快照映射（homes/房间/共享/去重/未归属/未知家庭/场景/读数/枚举 token/只读能力/离线）；规格失败/缺 spec/未知 spec 降级 + notices；scenes/shared 失败降级；认证失败 401；批次 ≤50（改成 3 验证 6 批）与单条失败；整批异常降级后恢复；15s 缓存/refresh/缓存命中仍检查 available；错误映射（LoginError/认证 APIError/普通 APIError/网络/解析）；控制成功映射 raw 值、更新缓存、code=0/1；控制失败 502/401；控制校验错误矩阵且不调用 set；无缓存先建快照；场景成功/失败/未知/无缓存；logout；leave+refreshed 回 real；过期重抓；并发锁串行；真实模式 insights 调用 get_statistics（stat_hour_v3、siid.piid）、统计失败降级与未知设备 404；米家智能插座3 日统计 ×0.01 换算、未收录型号不调用不猜倍率、自检温度不进入环境读数 |
| `tests/test_spec_client.py` | 14 | 请求 URL/参数/timeout=8/User-Agent、缓存文件结构、TTL（24h 内命中、超时重抓）；失败 None+60s 负缓存+恢复；畸形/500/404/JSON 错不缓存；timeout 上限 8；默认 requests.get 带超时（monkeypatch）；并发上限（10 个 3 并发，max_active 2–3）；坏缓存重抓；空输入 |

- 所有测试用 tmp_path（pytest 临时目录）作为 data-dir 与 fake API；不访问真实米家接口、不读取真实用户数据。
- fake `tests/helpers.py` 提供：`FakeMijiaAPI`（QR 两个私有方法、available、homes/devices/shared/scenes、get/set_devices_prop、run_scene、逐步门控/错误注入、调用计数）、
  `FakeSpecClient()`（不联网）、构造的 homes/devices/scenes/prop 值、`FakeClock`、`auth_payload`/`write_auth`；构造的 spec 覆盖 light / air-conditioner / sensor / read-only light / plain。
- 测试固定 `pytest.ini`：`testpaths=tests`、`pythonpath=.`（使 `import app` 与 `tests.helpers` 可用），并忽略 starlette 关于 httpx 的弃用警告。

### 实际进程验收（已执行）

```powershell
server\.venv\Scripts\python.exe server\tools\live_check.py
```

脚本用 `tempfile.mkdtemp` 的 data-dir（不碰真实用户数据）、动态空闲端口启动 `server/run.py`，用 `curl.exe` 调用并断言：
`/api/health` 200/1.0.0/pid → `/api/status` welcome → `/api/snapshot` 409 → `POST /api/demo/enter` 200（summary 20/19/10/7）→
`/api/snapshot` 200 → control brightness=60 200“已调至 60%”且 snapshot 读到 60 → 越界 422 INVALID_VALUE → 离线 409 DEVICE_OFFLINE →
`POST /api/scenes/scene-movie/run` 200 且吊灯 18/纱帘 0 → 未知场景 404 SCENE_NOT_FOUND → `POST /api/session/leave` 200 → snapshot 409；
最后 `taskkill /T /F` 结束进程树、`proc.wait`、检查端口不再监听、删除临时目录。本次结果 **ALL LIVE CHECKS PASSED，server stopped; port still open: False**。
（Windows venv 的 `python.exe` 是启动器，uvicorn 实际 pid 是它的子进程，脚本只断言健康返回的 pid 是正整数。）

## 8. 真实账号路径：仅单测 / 未实际验证

以下路径**没有用真实米家账号或真实云端数据验证过**，只有 mock 单测（或人工检查）覆盖：

1. **真实扫码登录**：`_get_qr_login_data()` / `_complete_qr_login(login_data)` 的真实网络长轮询、真实二维码被米家 App 扫描、
   同意协议/验证码/风控等；以及登录线程真实成功/失败/超时。状态机用 `FakeMijiaAPI` + `FakeClock` 覆盖成功/失败/超时/过期/迟到成功/取消/替换。
2. **真实 token 刷新与 `api.available`**：真实 `auth.json` 的启动探测、60s 库内缓存、过期 token 的 `_refresh_token`、真实 `LoginError`/`APIError` 码。
   错误映射用构造的 `LoginError`、`APIError(-10030)`、`requests.ConnectionError`、`ValueError` 覆盖。
3. **全部真实数据接口**：`get_homes_list` / `get_devices_list` / `get_shared_devices_list` / `get_scenes_list` / `get_devices_prop` /
   `set_devices_prop` / `run_scene` / `get_statistics` 的真实返回结构与字段（`roomlist[].dids`、`scene_id`、`isOnline`、`spec_type` 等按 mijiaAPI 5.0.0 源码与 CLI 用法构造）；
   共享设备真实形态、真实 `home_id` 类型差异、真实设备改名/离线等均未验证。`get_statistics` 除用 `FakeMijiaAPI` 构造测试外，已用运行中的应用抓到的真实账号数据核对米家智能插座3 的日统计倍率（×0.01）与米家智能温湿度计3 mini 的空历史返回；真实设备的其它统计 key、data_type、数值格式与支持范围仍应按型号实测核对，未核对前用电历史不展示。
4. **真实规格数据**：开发时实际拉取过两个公共 miot-spec 样本（`yeelink-lamp4` 的 light、`xiaomi-mc5` 的 air-conditioner）核对格式（HTTP 200，
   含 `comment` 中文枚举 label、`unit`、`value-range`、`value-list`、indicator-light 等）；但这些网络请求不在自动化测试里，测试用构造 spec。
   真实账号下各种品牌设备的映射覆盖度、重复 `mode` 属性选哪一个、单位/枚举 label 是否理想，未经全量验证。
5. **真实 `SpecClient` 网络路径**：`requests.get(timeout≤8)` 的真实 DNS/超时/证书行为、24h 缓存跨重启、负缓存；单测用 fake http_get 验证参数/缓存/并发，
   默认 `requests.get` 的 timeout=8 只用 monkeypatch 校验过。
6. **真实账号昵称**：mijiaAPI 5.0.0 的 QR 登录 auth_data 不含已知的昵称字段（源码 `_complete_qr_login` 只填 psecurity/nonce/ssecurity/passToken/
   userId/cUserId/cookies/expireTime）；`account.nickname` 优先取 auth_data 的 `nickname`/`userName`/`miliaoNick`/`name`，否则固定占位 `"米家用户"`。
   真实账号的显示名未经确认；`userId` 取 `userId`（回退 cUserId）。
7. **打包后的 exe**：`scripts/build-server.mjs`（PyInstaller onefile，`--collect-all mijiaAPI`、`--collect-submodules qrcode/uvicorn/...`、
   `--hidden-import qrcode.image.svg` 等）由 lead 维护；本次只验证源码运行（`.venv`），没有构建/运行打包产物。
8. **前端联调**：由 lead 做界面验收；后端只验证了 HTTP 契约（TestClient + 真实 uvicorn/curl）。

## 9. 已知取舍与遗留风险

- `mijiaAPI` 内部 `requests` 调用**没有超时**（库本身行为）：真实快照 / 控制 / 场景的请求可能被库的请求阻塞超过前端 25s fetch 超时。
  规格抓取已按契约用 ≤8s 超时；启动 `available` 探测用 6s 有界等待（超时先 welcome，后台探测完成后若 epoch 未变会转 real）。
  若需要进一步加固，可在服务层用线程/超时包装主 api 调用，但会引入线程泄漏/锁语义问题，本次未做。
- 快照缓存命中时每次都调用 `api.available`（库内部缓存 60s）：网络瞬断时 `available` 会返回 False → 按契约 401 + welcome（凭据保留，可 QR refreshed 恢复）；
  这可能把“暂时断网”显示成“登录失效”。
- `GET /api/status` 不主动重查 available（见第 3 节）；如果只轮询 status 而不请求 snapshot，凭据失效要到下一次 snapshot/control/scene 才会反映。
- 能力映射是启发式：同一设备多个服务出现同名属性时按“主服务优先 + 首个匹配”取一个（例如只取第一个 mode）；没有按品牌/型号精细调优。
  只读映射属性保留为 writable=false；写-only 能力会出现在 capabilities 但 state 没有该键。
- `indicator-light` / `device-information` 服务被跳过；其它 incidental 服务的同名属性仍可能参与映射（会先被主服务遮蔽）。
- 规格抓取失败只给 notice，不把失败原因暴露给前端；失败规格对应设备无 capabilities（因此控制返回 400 CAPABILITY_UNSUPPORTED）。
- 真实账号路径、多设备规模、token 过期/刷新等未用真实账号验证（见第 8 节）。
- 真实模式的能耗不伪造：`available:false` 空结构。
- `--demo` 只是“以 demo 启动”：之后通过 leave/QR 仍可进入 welcome/real（符合“启动参数可强制 demo”的启动语义）；若希望 --demo 永远锁死 demo，需要另行调整。
- QR staging 期间主 api 与 staging api 是两个实例（独立 `requests.Session` 与 auth 文件）；获得 lead 同意。长轮询期间其他接口不被锁阻塞。
- 并发：所有主 api 调用由服务 RLock 串行；若未来加入更多后台线程，需要遵循同一锁约定。

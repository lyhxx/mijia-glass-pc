# 米家桌面 · 流光 — 前后端 API 契约（v1）

后端：`server/` 下的 Python FastAPI 本地服务。前端（Electron 渲染进程）只通过 HTTP 访问该服务。服务仅监听 127.0.0.1。

## 运行方式

- 入口：`python server/run.py --port <port> --data-dir <dir>`（开发时可用 `server/.venv/Scripts/python.exe`）。
- 所有持久化（auth.json、spec 缓存、设置）都放在 `--data-dir` 里；不得写入仓库或用户主目录。
- `GET /api/health` 返回 `{ "ok": true, "version": "1.0.0", "pid": 123 }`，无需认证。
- CORS 允许任意来源（仅本机回环监听），方法 GET/POST/OPTIONS。
- 所有错误响应统一为：`{ "error": { "code": "SOME_CODE", "message": "面向用户的中文说明" } }`。
- 所有响应 `Content-Type: application/json`（SVG 以字符串字段返回）。
- 依赖：`mijiaAPI==5.0.0`、fastapi、uvicorn、pydantic、qrcode。二维码登录使用 mijiaAPI 5.0.0 已提供的 `_get_qr_login_data()` 与 `_complete_qr_login(login_data)`（不要在服务线程里调用会打印二维码并阻塞的 `api.login()`）。

## 核心数据模型（JSON）

```ts
type Mode = 'welcome' | 'real' | 'demo'
interface Account { nickname: string; userId: string }
interface StatusResponse {
  ok: true; version: string; mode: Mode; authenticated: boolean;
  account: Account | null; demoAvailable: true; mijiaApiVersion: string;
}
interface Room { id: string; name: string; deviceCount: number }
interface Home { id: string; name: string; roomCount: number; deviceCount: number; onlineCount: number; rooms: Room[] }
type DeviceCategory = 'light'|'air-conditioner'|'curtain'|'purifier'|'humidifier'|'fan'|'switch'|'outlet'|'sensor'|'vacuum'|'speaker'|'heater'|'pet-feeder'|'gateway'|'lock'|'camera'|'other'
type CapabilityKey = 'power'|'brightness'|'colorTemp'|'targetTemp'|'mode'|'fanSpeed'|'position'|'humidity'|'volume'|'speed'
interface Capability {
  key: CapabilityKey; type: 'boolean'|'range'|'enum'; label: string; writable: boolean;
  range?: { min: number; max: number; step: number; unit?: string };
  options?: { value: string; label: string }[];
}
interface Device {
  id: string; name: string; model: string; category: DeviceCategory;
  homeId: string; homeName: string; roomId: string; roomName: string;
  online: boolean; shared?: boolean;
  capabilities: Capability[];
  state: Record<string, boolean | number | string>;
}
interface Scene { id: string; name: string; homeId: string; homeName: string; kind: string }
interface EnergyDay { label: string; date: string; kwh: number }
interface EnergySummary {
  available: boolean; totalKwh: number; previousKwh: number | null; unit: string;
  daily: EnergyDay[]; breakdown: { name: string; category: DeviceCategory; kwh: number }[];
  insight: string;
}
interface Snapshot {
  mode: 'real' | 'demo'; generatedAt: string; homes: Home[]; devices: Device[]; scenes: Scene[];
  energy: EnergySummary;
  summary: { deviceCount: number; onlineCount: number; roomCount: number; sceneCount: number };
  notices: string[];
}
interface InsightPoint { label: string; value: number }
interface EnergyInsight {
  available: boolean; currentPowerW: number | null; todayKwh: number | null; weekKwh: number | null;
  totalKwh: number | null; unit: string; daily: EnergyDay[]; message: string | null;
}
interface ClimateInsight {
  available: boolean; current: number | null; unit: string; average: number | null;
  minimum: number | null; maximum: number | null; points: InsightPoint[]; message: string | null;
}
interface DeviceInsight {
  deviceId: string; generatedAt: string; source: 'demo' | 'mijia' | 'unavailable';
  energy: EnergyInsight; temperature: ClimateInsight | null; humidity: ClimateInsight | null; message: string | null;
}
```

- `state` 的键：每个 capability 的 key 都应在 state 里有值（在线设备）。此外可使用读数键：`temperature`（℃）、`humidity`（%）、`pm25`（μg/m³）、`battery`（%）、`powerW`（W，实时功率）、`energyKwh`（kWh，仅演示数据或已确认累计口径时使用；真实快照不再直接映射 `power-consumption` 原始值）。
- 能力约束：`power` 为 boolean；`brightness` 0–100 %（空调等不需要）；`colorTemp` K；`targetTemp` ℃；`position` 0–100 %；`humidity` 30–80 %；`volume` 0–100；`mode`/`fanSpeed`/`speed` 为 enum，state 值使用 option.value 字符串。
- `scene.kind` 建议令牌：`morning` `home` `movie` `focus` `sleep` `away` `garden` `automation`。真实场景按名称关键词映射，否则 `automation`。

## 端点

### 1. `GET /api/status`
返回 `StatusResponse`。启动时如 `auth.json` 存在且 `api.available` 为真，`mode = "real"`；启动参数 `--demo` 可强制 demo；否则 `welcome`。`available` 检查失败/无凭据时 `authenticated=false`, `mode="welcome"`。

### 2. `POST /api/demo/enter`
切换到演示模式并返回 `{ "status": StatusResponse, "snapshot": Snapshot }`。无需登录，不联网。退出演示用 `/api/session/leave`。

### 3. `POST /api/session/leave`
退出当前模式（demo → welcome；real 仅把模式切到 welcome 但保留凭据）。返回 `StatusResponse`。

### 4. `POST /api/auth/qr`
开始二维码登录。返回 `{ "sessionId": string | null, "status": "waiting"|"authenticated"|"failed"|"expired", "qrSvg": string | null, "message": string, "expiresInSeconds": number }`。
- `mijiaAPI(auth_path)` 的 `_get_qr_login_data()` 若返回 `refreshed=True`，直接标记已登录并返回 `status:"authenticated", sessionId:null`。
- 否则从 `loginUrl` 本地生成完整二维码 SVG 字符串，保存登录数据并启动后台 daemon 线程调用 `_complete_qr_login(login_data)`。
- 同一时间仅保留一个等待中的会话；重复 POST 若旧会话仍在等待，返回同一会话。二维码 120 秒过期。
- 后台线程成功：写 auth（mijiaAPI 自己会保存到传入的 auth 路径）、模式切为 real、清空快照缓存。旧会话/过期会话的成功不得影响当前模式。
- 出错：返回错误；线程失败写入会话 `status:"failed"` 与中文 message。不要记录或返回 auth 凭据、passToken、cookies、loginUrl。

### 5. `GET /api/auth/qr/{session_id}`
返回 `{ "status": "waiting"|"authenticated"|"failed"|"expired", "message": string }`。未知 session → 404 `QR_SESSION_NOT_FOUND`。前端每 1.5s 轮询。

### 6. `POST /api/auth/logout`
删除 auth 文件、清空 `auth_data`、模式设为 welcome、清空缓存。返回 `StatusResponse`。

### 7. `GET /api/snapshot?refresh=false`
- welcome：409 `NO_ACTIVE_SESSION`；demo：返回演示快照；real：从米家接口读取真实家庭/设备/场景并返回标准化 Snapshot。
- real 快照默认缓存 15 秒；`refresh=true` 强制刷新。缓存不能短路认证失效检查：刷新失败时返回 401 `AUTH_REQUIRED`（前端会回到登录/连接页）。
- 真实设备数量、名称、房间、家庭都必须来自接口；不得伪造真实数据。规格获取失败时仍列出设备，但 capabilities 可为空并写入 notices。
- 演示数据合法地包含丰富的灯光、空调、窗帘、净化器、加湿器、插座、传感器、音箱等，不应联网。

### 8. `POST /api/devices/{device_id}/control`
请求体 `{ "capability": "brightness", "value": 60 }`。返回 `{ "device": Device, "message": "已调至 60%" }`。
- 校验 capability 存在且可写、value 类型/范围/enum 合法；否则 422 `INVALID_VALUE` / 400 `CAPABILITY_UNSUPPORTED`。离线设备 409 `DEVICE_OFFLINE`。
- demo：改变内存里的设备状态，返回更新后的 Device。
- real：解析该设备该能力的 MIoT 属性（siid/piid），调用 `api.set_devices_prop`，code 0/1 视为成功（1 为网关已接收），其余 502 `MIJIA_ERROR`。成功后同步更新缓存中的状态并返回设备；不要求立刻重读。

### 9. `POST /api/scenes/{scene_id}/run`
返回 `{ "ok": true, "message": "场景已执行" }`。未知场景 404 `SCENE_NOT_FOUND`；demo 要改变对应场景涉及的设备状态；real 调 `api.run_scene(scene_id, home_id)`，返回 False 时 502 `SCENE_FAILED`。

### 10. `GET /api/devices/{device_id}/insights`
返回单台设备的用电与环境历史（`DeviceInsight`）。未知设备 404 `DEVICE_NOT_FOUND`；welcome 409 `NO_ACTIVE_SESSION`。

- **demo**：计量插座与开关返回 `energy.available=true`，包含当前功率、今日 / 本周 / 累计用电和 7 天序列；温湿度计返回 24 小时温度与湿度序列（`points[].label` 为 HH:MM，最后一点等于当前读数）。没有计量/环境能力的设备返回 `available=false` 与中文 `message`，不伪造数据。
- **real**：`state.powerW` 来自 MIoT 属性 `electric-power`（单位 W）。`power-consumption` / `electric-energy` 的原始值不直接映射为 `energyKwh`，因为不同型号倍率不同（例如 `cuco.plug.v3` 的 `power-consumption` 单位是 0.01 kWh）。温湿度 / PM2.5 读数只接受环境类服务（`environment`、`temperature`、`humidity`、`sensor`、`air-quality` 等），忽略例如插座 `on-off-count` 里的自检温度。
- **real 用电历史**：只对 `ENERGY_STAT_PROFILES` 中已核对口径的型号调用 `api.get_statistics`。目前收录 `cuco.plug.v3`（米家智能插座3）：`key="11.1"`、`data_type="stat_day_v3"`、原始值 × 0.01 = kWh（近 7 天，按日聚合）。`currentPowerW` 取 `state.powerW`；`todayKwh`/`weekKwh`/`daily[].kwh` 为换算后的 kWh；`totalKwh` 暂为 `null`（未核对的累计属性不展示）。未收录的插座/开关不调用统计、不猜测倍率，返回 `available=false`、`totalKwh=null`（有则保留 `currentPowerW`）并给出中文说明。
- **real 温湿度历史**：对规格中的环境读数属性调用 `api.get_statistics({did, key: '<siid>.<piid>', data_type: "stat_hour_v3", limit: 24, ...})`；接口未返回数据时 `available=false`，保留 `current` 并在 `message` 说明。若接口返回空、不支持或普通异常，端点仍返回 200；认证失效仍返回 401。
- 前端在设备详情中展示用电记录（七日合计 + 每日柱状图）与温湿度历史（范围 + 折线图）；当前功率与当前温湿度只在顶部读数区出现一次，不在历史区重复；没有可用历史时只显示说明，不显示“过去 24 小时 / 每小时记录”等误导性图表。

## 真实模式映射要求

- 家庭：`api.get_homes_list()`；设备：`api.get_devices_list()` + `api.get_shared_devices_list()`（去重，共享设备 homeId="shared"、homeName="共享设备"）。房间归属从 home.roomlist[].dids 反查。未归属设备房间名 "未分配"。
- 场景：`api.get_scenes_list()`；通过 device 的 `home_id` / scene 的 `home_id` 对齐。
- 设备分类：优先从 `spec_type` 的 `device:<type>` 段推断，其次 model 关键词，映射到允许的 DeviceCategory，默认 other。
- 规格：获取 `https://miot-spec.org/miot-spec-v2/instance?type=<spec_type>`，超时 ≤8s，原始结果按 spec_type 缓存到 data-dir 至少 24h；并发抓取应限量。解析 `services[].properties[]`，按属性 type 后缀映射：`on→power`、`brightness→brightness`、`color-temperature→colorTemp`、`target-temperature→targetTemp`、`mode→mode`、`fan-level`/`fan-speed→fanSpeed`、`target-position→position`、`target-humidity→humidity`、`volume→volume`、`speed→speed`。只把 access 含 write 的属性作为可写 capability；value-list 转成 options（value 用字符串化后的原值或稳定令牌），value-range 转 range。读数：`temperature`、`relative-humidity`/`humidity`、`pm2.5-density`/`pm25-density`、`battery-level`、`electric-power` 映射为 state 的 temperature/humidity/pm25/battery/powerW；温湿度 / PM2.5 仅从环境类服务读取。`power-consumption` / `electric-energy` 不再作为通用原始读数映射；真实用电统计走已核对型号的 `ENERGY_STAT_PROFILES`。
- 设备名称：`localize_device_name(name, model)` 仅对已知型号的米家官方英文产品名做中文映射（`cuco.plug.v3 → 米家智能插座3`、`xiaomi.sensor_ht.mini → 米家智能温湿度计3 mini`、`xiaomi.printer.ricott → 米家口袋照片打印机Pro`），保留末尾编号；中文名或自定义英文名保持原样。
- 读数：汇总所有可读 capability 属性和读数属性，`api.get_devices_prop` 批量查询（建议每批 ≤50 条），按 (did, siid, piid) 回填。单条失败不阻塞其它字段。
- 所有 mijaAPI 调用需串行/加锁，避免刷新、控制、登录线程并发写 auth。网络/API 异常转为上述统一错误结构，不把堆栈或凭据返回给前端。

## 演示数据（建议，前端不硬编码 ID）

- 家庭 1「云栖公寓」：17 台设备（16 在线），房间 客厅 / 主卧 / 书房 / 次卧 / 厨房 / 阳台 / 玄关；包括：客厅吊灯（light, power=true, brightness=68, colorTemp=3800, temperature=24.6, humidity=52, pm25=12）、落地阅读灯、客厅空调（AC, targetTemp=24, mode=cool, fanSpeed=auto）、南向纱帘（curtain position=72）、空气净化器（purifier, pm25=12, mode=auto）、主卧床头灯、主卧空调、无雾加湿器（humidity=55, mode=auto）、书房屏幕挂灯、书房智能插座（powerW=86.5, energyKwh=128.6）、次卧吸顶灯（离线）、厨房温湿度计（sensor，仅读数，含 24h 温湿度历史）、阳台遮光帘、玄关感应灯、玄关墙壁开关（switch, powerW=24.8, energyKwh=42.35）、小爱音箱（volume=35）、扫拖机器人（vacuum，仅读数 battery=78）。合计 20 台（17 + 3），19 在线。
- 家庭 2「湖畔小院」：3 台设备（庭院灯、客厅空调、安防摄像头）。
- 设备洞察（demo）：计量插座与开关提供 7 天用电序列（各设备当日/本周/累计值见 `demo_data.DEMO_DEVICE_ENERGY`）；温湿度计提供 24 小时温湿度曲线。
- 场景 7 个：晨起模式(morning)、回家模式(home)、观影模式(movie)、专注模式(focus)、晚安模式(sleep)、离家模式(away)、庭院晚风(garden)。demo 执行场景需改变相关设备状态。
- 演示账户：`{ "nickname": "林逸", "userId": "demo" }`。
- 能耗：可用演示统计（如本周 42.8 kWh，前一周 48.6，7 天序列 + 按类别拆分 + 洞察）。真实模式 `available:false`，totalKwh=0，previousKwh=null，daily=[], breakdown=[], insight="接入更多米家电器后，这里会显示能耗趋势。"（前端将显示空状态）。
- 演示时间动态生成 generatedAt；每日数据日期相对今天。

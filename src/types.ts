export type Mode = 'welcome' | 'real' | 'demo'
export type PageKey = 'overview' | 'devices' | 'scenes' | 'energy' | 'settings'
export type ThemeMode = 'light' | 'dark'

export interface Account { nickname: string; userId: string }

export interface StatusResponse {
  ok: true
  version: string
  mode: Mode
  authenticated: boolean
  account: Account | null
  demoAvailable: boolean
  mijiaApiVersion: string
}

export interface Room { id: string; name: string; deviceCount: number }
export interface Home {
  id: string
  name: string
  roomCount: number
  deviceCount: number
  onlineCount: number
  rooms: Room[]
}

export type DeviceCategory =
  | 'light'
  | 'air-conditioner'
  | 'curtain'
  | 'purifier'
  | 'humidifier'
  | 'fan'
  | 'switch'
  | 'outlet'
  | 'sensor'
  | 'vacuum'
  | 'speaker'
  | 'heater'
  | 'pet-feeder'
  | 'gateway'
  | 'lock'
  | 'camera'
  | 'other'

export type CapabilityKey =
  | 'power'
  | 'brightness'
  | 'colorTemp'
  | 'targetTemp'
  | 'mode'
  | 'fanSpeed'
  | 'position'
  | 'humidity'
  | 'volume'
  | 'speed'

export interface CapabilityRange { min: number; max: number; step: number; unit?: string }
export interface CapabilityOption { value: string; label: string }
export interface Capability {
  key: CapabilityKey
  type: 'boolean' | 'range' | 'enum'
  label: string
  writable: boolean
  range?: CapabilityRange
  options?: CapabilityOption[]
}

export type StateValue = boolean | number | string
export interface Device {
  id: string
  name: string
  model: string
  category: DeviceCategory
  homeId: string
  homeName: string
  roomId: string
  roomName: string
  online: boolean
  shared?: boolean
  capabilities: Capability[]
  state: Record<string, StateValue>
}

export interface Scene { id: string; name: string; homeId: string; homeName: string; kind: string }
export interface EnergyDay { label: string; date: string; kwh: number }
export interface EnergyBreakdown { name: string; category: DeviceCategory; kwh: number }
export interface EnergySummary {
  available: boolean
  totalKwh: number
  previousKwh: number | null
  unit: string
  daily: EnergyDay[]
  breakdown: EnergyBreakdown[]
  insight: string
}
export interface InsightPoint { label: string; value: number }
export interface EnergyInsight {
  available: boolean
  currentPowerW: number | null
  todayKwh: number | null
  weekKwh: number | null
  totalKwh: number | null
  unit: string
  daily: EnergyDay[]
  message: string | null
}
export interface ClimateInsight {
  available: boolean
  current: number | null
  unit: string
  average: number | null
  minimum: number | null
  maximum: number | null
  points: InsightPoint[]
  message: string | null
}
export interface DeviceInsight {
  deviceId: string
  generatedAt: string
  source: 'demo' | 'mijia' | 'unavailable'
  energy: EnergyInsight
  temperature: ClimateInsight | null
  humidity: ClimateInsight | null
  message: string | null
}
export interface SnapshotSummary { deviceCount: number; onlineCount: number; roomCount: number; sceneCount: number }
export interface Snapshot {
  mode: 'real' | 'demo'
  generatedAt: string
  homes: Home[]
  devices: Device[]
  scenes: Scene[]
  energy: EnergySummary
  summary: SnapshotSummary
  notices: string[]
}

export interface StatusPayload {
  ok: true
  version: string
  mode: Mode
  authenticated: boolean
  account: Account | null
  demoAvailable: boolean
  mijiaApiVersion: string
}
export interface DemoEnterResponse { status: StatusResponse; snapshot: Snapshot }
export interface QrSession {
  sessionId: string | null
  status: 'waiting' | 'authenticated' | 'failed' | 'expired'
  qrSvg: string | null
  message: string
  expiresInSeconds: number
}
export interface QrPoll { status: 'waiting' | 'authenticated' | 'failed' | 'expired'; message: string }
export interface ControlResult { device: Device; message: string }
export interface SceneRunResult { ok: boolean; message: string }

export interface DesktopBridge {
  isDesktop: boolean
  apiBase: string
  platform: string
  windowControls: {
    minimize: () => Promise<void>
    toggleMaximize: () => Promise<boolean>
    close: () => Promise<void>
    isMaximized: () => Promise<boolean>
    onMaximizedChange: (callback: (value: boolean) => void) => () => void
  }
  app: {
    getInfo: () => Promise<{ version: string; isPackaged: boolean; platform: string; electron: string; userData: string }>
    getAutoLaunch: () => Promise<boolean>
    setAutoLaunch: (enabled: boolean) => Promise<boolean>
    openExternal: (url: string) => Promise<boolean>
    onBackendStopped: (callback: (info: { code: number | null; signal: string | null }) => void) => () => void
  }
}

declare global {
  interface Window { mijiaDesktop?: DesktopBridge }
}

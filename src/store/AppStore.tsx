import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { toast } from '@/components/liquid-glass/glass-toast'
import { api, ApiError, errorMessage } from '@/lib/api'
import type { ControlResult, Device, PageKey, SceneRunResult, Snapshot, StatusResponse, ThemeMode } from '@/types'

const DEMO_PREF_KEY = 'mijia-glass:demo-pref'
const THEME_KEY = 'mijia-glass:theme'
const FAVORITES_KEY = 'mijia-glass:favorites'
const HOME_KEY = 'mijia-glass:home'
const REFRESH_KEY = 'mijia-glass:refresh-seconds'
const MOTION_KEY = 'mijia-glass:ambient-motion'

function readStorage(key: string): string | null {
  try { return localStorage.getItem(key) } catch { return null }
}
function writeStorage(key: string, value: string | null) {
  try {
    if (value === null) localStorage.removeItem(key)
    else localStorage.setItem(key, value)
  } catch {}
}

export interface AppContextValue {
  status: StatusResponse | null
  snapshot: Snapshot | null
  booting: boolean
  bootError: string | null
  refreshing: boolean
  enteringDemo: boolean
  page: PageKey
  theme: ThemeMode
  homeId: string
  activeHomeId: string
  favoriteIds: string[]
  selectedDeviceId: string | null
  selectedDevice: Device | null
  loginOpen: boolean
  refreshSeconds: number
  ambientMotion: boolean
  setPage: (page: PageKey) => void
  setTheme: (theme: ThemeMode) => void
  setHomeId: (id: string) => void
  setRefreshSeconds: (seconds: number) => void
  setAmbientMotion: (enabled: boolean) => void
  toggleFavorite: (id: string) => void
  openDevice: (id: string) => void
  closeDevice: () => void
  openLogin: () => void
  closeLogin: () => void
  bootstrap: () => Promise<void>
  refresh: (force?: boolean, announce?: boolean, silent?: boolean) => Promise<void>
  enterDemo: () => Promise<void>
  leaveDemo: () => Promise<void>
  logout: () => Promise<void>
  completeLogin: () => Promise<void>
  controlDevice: (id: string, capability: string, value: boolean | number | string) => Promise<ControlResult | null>
  runScene: (id: string) => Promise<SceneRunResult | null>
  isDevicePending: (id: string, capability: string) => boolean
  isScenePending: (id: string) => boolean
}

const AppContext = createContext<AppContextValue | null>(null)

function initialTheme(): ThemeMode {
  const saved = readStorage(THEME_KEY)
  if (saved === 'dark' || saved === 'light') return saved
  return 'light'
}
function initialFavorites(): string[] {
  try {
    const parsed = JSON.parse(readStorage(FAVORITES_KEY) || '[]')
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === 'string') : []
  } catch { return [] }
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<StatusResponse | null>(null)
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null)
  const [booting, setBooting] = useState(true)
  const [bootError, setBootError] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)
  const [enteringDemo, setEnteringDemo] = useState(false)
  const [page, setPageState] = useState<PageKey>('overview')
  const [theme, setThemeState] = useState<ThemeMode>(initialTheme)
  const [homeId, setHomeIdState] = useState<string>(() => readStorage(HOME_KEY) || '')
  const [favoriteIds, setFavoriteIds] = useState<string[]>(initialFavorites)
  const [selectedDeviceId, setSelectedDeviceId] = useState<string | null>(null)
  const [loginOpen, setLoginOpen] = useState(false)
  const [refreshSeconds, setRefreshSecondsState] = useState<number>(() => {
    const value = Number(readStorage(REFRESH_KEY))
    return [15, 30, 60, 120].includes(value) ? value : 30
  })
  const [ambientMotion, setAmbientMotionState] = useState<boolean>(() => readStorage(MOTION_KEY) !== '0')
  const [pendingControls, setPendingControls] = useState<Record<string, boolean>>({})
  const [pendingScenes, setPendingScenes] = useState<Record<string, boolean>>({})
  const refreshingRef = useRef(false)
  const statusRef = useRef<StatusResponse | null>(null)
  statusRef.current = status

  const applyStatus = useCallback((next: StatusResponse) => setStatus(next), [])

  const applySnapshot = useCallback((next: Snapshot) => {
    setSnapshot(next)
    setHomeIdState((previous) => {
      if (previous && next.homes.some((home) => home.id === previous)) return previous
      const saved = readStorage(HOME_KEY)
      if (saved && next.homes.some((home) => home.id === saved)) return saved
      return next.homes[0]?.id ?? ''
    })
  }, [])

  const handleAuthLost = useCallback(() => {
    setStatus((previous) => previous ? { ...previous, mode: 'welcome', authenticated: false, account: null } : previous)
    setSnapshot(null)
    setSelectedDeviceId(null)
    setLoginOpen(false)
    setPageState('overview')
  }, [])

  const handleError = useCallback((error: unknown, fallback = '出了点小状况，请再试一次') => {
    if (error instanceof ApiError && error.code === 'AUTH_REQUIRED') {
      handleAuthLost()
      toast.error('登录已失效', { description: '请重新用米家 App 扫码连接' })
      return
    }
    toast.error(fallback, { description: errorMessage(error) })
  }, [handleAuthLost])

  const loadFromServer = useCallback(async (force: boolean) => {
    const nextSnapshot = await api.snapshot(force)
    applySnapshot(nextSnapshot)
    return nextSnapshot
  }, [applySnapshot])

  const bootstrap = useCallback(async () => {
    setBooting(true)
    setBootError(null)
    try {
      const nextStatus = await api.status()
      applyStatus(nextStatus)
      if (nextStatus.mode === 'welcome' && readStorage(DEMO_PREF_KEY) === '1') {
        try {
          const demo = await api.enterDemo()
          applyStatus(demo.status)
          applySnapshot(demo.snapshot)
          setBooting(false)
          return
        } catch {
          writeStorage(DEMO_PREF_KEY, null)
        }
      }
      if (nextStatus.mode !== 'welcome') {
        try {
          await loadFromServer(false)
        } catch (error) {
          if (error instanceof ApiError && error.code === 'AUTH_REQUIRED') {
            handleAuthLost()
          } else {
            throw error
          }
        }
      }
    } catch (error) {
      setBootError(errorMessage(error))
    } finally {
      setBooting(false)
    }
  }, [applySnapshot, applyStatus, handleAuthLost, loadFromServer])

  useEffect(() => { void bootstrap() }, [bootstrap])

  useEffect(() => {
    const root = document.documentElement
    root.dataset.theme = theme
    root.classList.toggle('dark', theme === 'dark')
    root.style.colorScheme = theme
    writeStorage(THEME_KEY, theme)
  }, [theme])

  useEffect(() => {
    document.documentElement.dataset.motion = ambientMotion ? 'on' : 'off'
    writeStorage(MOTION_KEY, ambientMotion ? '1' : '0')
  }, [ambientMotion])

  useEffect(() => {
    setSelectedDeviceId((current) => {
      if (!current) return current
      return snapshot?.devices.some((device) => device.id === current) ? current : null
    })
  }, [snapshot])

  const refresh = useCallback(async (force = false, announce = false, silent = false) => {
    const currentStatus = statusRef.current
    if (!currentStatus || currentStatus.mode === 'welcome' || refreshingRef.current) return
    refreshingRef.current = true
    setRefreshing(true)
    try {
      const nextSnapshot = await loadFromServer(force)
      if (announce) {
        toast.success('已同步最新状态', { description: nextSnapshot.mode === 'demo' ? '演示空间已刷新' : '来自米家的最新设备状态' })
      }
    } catch (error) {
      if (error instanceof ApiError && error.code === 'AUTH_REQUIRED') {
        handleAuthLost()
        if (!silent) toast.error('登录已失效', { description: '请重新用米家 App 扫码连接' })
      } else if (announce) {
        toast.error('同步失败', { description: errorMessage(error) })
      }
    } finally {
      refreshingRef.current = false
      setRefreshing(false)
    }
  }, [handleAuthLost, loadFromServer])

  useEffect(() => {
    if (status?.mode !== 'real' || refreshSeconds <= 0) return
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') void refresh(false, false, true)
    }, refreshSeconds * 1000)
    return () => window.clearInterval(timer)
  }, [refresh, refreshSeconds, status?.mode])

  const enterDemo = useCallback(async () => {
    setEnteringDemo(true)
    try {
      const demo = await api.enterDemo()
      applyStatus(demo.status)
      applySnapshot(demo.snapshot)
      writeStorage(DEMO_PREF_KEY, '1')
      setPageState('overview')
      setSelectedDeviceId(null)
      setLoginOpen(false)
    } catch (error) {
      handleError(error, '演示空间没能打开')
      throw error
    } finally {
      setEnteringDemo(false)
    }
  }, [applySnapshot, applyStatus, handleError])

  const leaveDemo = useCallback(async () => {
    try {
      const nextStatus = await api.leaveSession()
      applyStatus(nextStatus)
      setSnapshot(null)
      setSelectedDeviceId(null)
      setPageState('overview')
      writeStorage(DEMO_PREF_KEY, null)
    } catch (error) {
      handleError(error, '暂时无法退出演示空间')
    }
  }, [applyStatus, handleError])

  const logout = useCallback(async () => {
    try {
      const nextStatus = await api.logout()
      applyStatus(nextStatus)
      setSnapshot(null)
      setSelectedDeviceId(null)
      setLoginOpen(false)
      setPageState('overview')
      writeStorage(DEMO_PREF_KEY, null)
      toast.success('已退出米家账号', { description: '本地登录凭据已清除' })
    } catch (error) {
      handleError(error, '退出登录失败')
    }
  }, [applyStatus, handleError])

  const completeLogin = useCallback(async () => {
    const nextStatus = await api.status()
    if (!nextStatus.authenticated) throw new ApiError('登录状态尚未生效，请重新扫码', 'AUTH_FAILED')
    applyStatus(nextStatus)
    writeStorage(DEMO_PREF_KEY, null)
    const nextSnapshot = await loadFromServer(true)
    setPageState('overview')
    setSelectedDeviceId(null)
    setLoginOpen(false)
    toast.success('已连接米家', { description: `已同步 ${nextSnapshot.devices.length} 台设备到桌面` })
  }, [applyStatus, loadFromServer])

  const controlDevice = useCallback(async (id: string, capability: string, value: boolean | number | string) => {
    const previous = snapshot?.devices.find((device) => device.id === id) ?? null
    const pendingKey = id + ':' + capability
    setPendingControls((current) => ({ ...current, [pendingKey]: true }))
    if (previous) {
      setSnapshot((current) => current ? { ...current, devices: current.devices.map((device) => device.id === id ? { ...device, state: { ...device.state, [capability]: value } } : device) } : current)
    }
    try {
      const result = await api.control(id, capability, value)
      setSnapshot((current) => current ? { ...current, devices: current.devices.map((device) => device.id === id ? result.device : device) } : current)
      return result
    } catch (error) {
      if (previous) {
        const oldValue = previous.state[capability]
        setSnapshot((current) => current ? { ...current, devices: current.devices.map((device) => device.id === id ? { ...device, state: { ...device.state, [capability]: oldValue } } : device) } : current)
      }
      handleError(error)
      throw error
    } finally {
      setPendingControls((current) => { const next = { ...current }; delete next[pendingKey]; return next })
    }
  }, [handleError, snapshot])

  const runScene = useCallback(async (id: string) => {
    const scene = snapshot?.scenes.find((item) => item.id === id)
    setPendingScenes((current) => ({ ...current, [id]: true }))
    try {
      const result = await api.runScene(id)
      try { await loadFromServer(false) } catch (error) { if (error instanceof ApiError && error.code === 'AUTH_REQUIRED') throw error }
      toast.success(`「${scene?.name ?? '场景'}」已执行`, { description: statusRef.current?.mode === 'demo' ? '演示空间里的设备已按场景联动' : (result.message || '米家场景已触发') })
      return result
    } catch (error) {
      handleError(error, '场景执行失败')
      throw error
    } finally {
      setPendingScenes((current) => { const next = { ...current }; delete next[id]; return next })
    }
  }, [handleError, loadFromServer, snapshot])

  const setPage = useCallback((next: PageKey) => {
    setPageState(next)
  }, [])
  const setTheme = useCallback((next: ThemeMode) => setThemeState(next), [])
  const setHomeId = useCallback((id: string) => {
    setHomeIdState(id)
    writeStorage(HOME_KEY, id)
  }, [])
  const setRefreshSeconds = useCallback((seconds: number) => {
    const allowed = [15, 30, 60, 120].includes(seconds) ? seconds : 30
    setRefreshSecondsState(allowed)
    writeStorage(REFRESH_KEY, String(allowed))
  }, [])
  const setAmbientMotion = useCallback((enabled: boolean) => setAmbientMotionState(enabled), [])
  const toggleFavorite = useCallback((id: string) => {
    setFavoriteIds((current) => {
      const next = current.includes(id) ? current.filter((item) => item !== id) : [...current, id]
      writeStorage(FAVORITES_KEY, JSON.stringify(next))
      return next
    })
  }, [])
  const openDevice = useCallback((id: string) => setSelectedDeviceId(id), [])
  const closeDevice = useCallback(() => setSelectedDeviceId(null), [])
  const openLogin = useCallback(() => setLoginOpen(true), [])
  const closeLogin = useCallback(() => setLoginOpen(false), [])
  const isDevicePending = useCallback((id: string, capability: string) => Boolean(pendingControls[id + ':' + capability]), [pendingControls])
  const isScenePending = useCallback((id: string) => Boolean(pendingScenes[id]), [pendingScenes])

  const activeHomeId = useMemo(() => {
    if (!snapshot) return homeId
    return snapshot.homes.some((home) => home.id === homeId) ? homeId : (snapshot.homes[0]?.id ?? '')
  }, [homeId, snapshot])
  const selectedDevice = useMemo(() => snapshot?.devices.find((device) => device.id === selectedDeviceId) ?? null, [selectedDeviceId, snapshot])

  const value = useMemo<AppContextValue>(() => ({
    status, snapshot, booting, bootError, refreshing, enteringDemo, page, theme, homeId, activeHomeId,
    favoriteIds, selectedDeviceId, selectedDevice, loginOpen, refreshSeconds, ambientMotion,
    setPage, setTheme, setHomeId, setRefreshSeconds, setAmbientMotion, toggleFavorite, openDevice, closeDevice,
    openLogin, closeLogin, bootstrap, refresh, enterDemo, leaveDemo, logout, completeLogin, controlDevice, runScene,
    isDevicePending, isScenePending,
  }), [status, snapshot, booting, bootError, refreshing, enteringDemo, page, theme, homeId, activeHomeId, favoriteIds,
    selectedDeviceId, selectedDevice, loginOpen, refreshSeconds, ambientMotion, setPage, setTheme, setHomeId,
    setRefreshSeconds, setAmbientMotion, toggleFavorite, openDevice, closeDevice, openLogin, closeLogin, bootstrap,
    refresh, enterDemo, leaveDemo, logout, completeLogin, controlDevice, runScene, isDevicePending, isScenePending])

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}

export function useApp() {
  const context = useContext(AppContext)
  if (!context) throw new Error('useApp must be used inside AppProvider')
  return context
}

import type { ControlResult, DemoEnterResponse, DeviceInsight, QrPoll, QrSession, SceneRunResult, Snapshot, StatusResponse } from '@/types'

const desktopBase = typeof window !== 'undefined' ? window.mijiaDesktop?.apiBase : ''
export const API_BASE = (desktopBase || import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')

export class ApiError extends Error {
  code: string
  status: number
  constructor(message: string, code = 'REQUEST_FAILED', status = 0) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(API_BASE + path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
      signal: init?.signal ?? AbortSignal.timeout(25000),
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'TimeoutError') {
      throw new ApiError('请求超时了，请稍后再试', 'TIMEOUT')
    }
    throw new ApiError('连接不上本地米家服务，请确认后端已启动', 'NETWORK_ERROR')
  }
  if (!response.ok) {
    let body: { error?: { code?: string; message?: string }; detail?: { code?: string; message?: string } } | null = null
    try { body = await response.json() } catch {}
    const info = body?.error ?? body?.detail
    throw new ApiError(info?.message || '服务返回了意外结果，请稍后再试', info?.code || 'HTTP_' + response.status, response.status)
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const api = {
  status: () => request<StatusResponse>('/api/status'),
  enterDemo: () => request<DemoEnterResponse>('/api/demo/enter', { method: 'POST', body: '{}' }),
  leaveSession: () => request<StatusResponse>('/api/session/leave', { method: 'POST', body: '{}' }),
  startQr: () => request<QrSession>('/api/auth/qr', { method: 'POST', body: '{}' }),
  pollQr: (sessionId: string) => request<QrPoll>('/api/auth/qr/' + encodeURIComponent(sessionId)),
  logout: () => request<StatusResponse>('/api/auth/logout', { method: 'POST', body: '{}' }),
  snapshot: (refresh = false) => request<Snapshot>('/api/snapshot' + (refresh ? '?refresh=true' : '')),
  control: (deviceId: string, capability: string, value: boolean | number | string) =>
    request<ControlResult>('/api/devices/' + encodeURIComponent(deviceId) + '/control', {
      method: 'POST', body: JSON.stringify({ capability, value }),
    }),
  runScene: (sceneId: string) => request<SceneRunResult>('/api/scenes/' + encodeURIComponent(sceneId) + '/run', { method: 'POST', body: '{}' }),
  insights: (deviceId: string) => request<DeviceInsight>('/api/devices/' + encodeURIComponent(deviceId) + '/insights'),
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error && error.message) return error.message
  return '出了点小状况，请再试一次'
}

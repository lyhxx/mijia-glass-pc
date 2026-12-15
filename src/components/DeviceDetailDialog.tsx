import { useRef, type CSSProperties } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { Cancel01Icon, StarIcon, Wifi01Icon, WifiOff01Icon } from '@hugeicons/core-free-icons'
import { GlassDialog, GlassDialogContent, GlassDialogDescription, GlassDialogTitle } from '@/components/liquid-glass/glass-dialog'
import { CATEGORY_META, stateNumber } from '@/lib/deviceMeta'
import { useApp } from '@/store/AppStore'
import type { Device } from '@/types'
import { DeviceControls } from './DeviceControls'
import { DeviceInsightPanel } from './DeviceInsight'

interface ReadingItem { label: string; value: string; unit: string }

function collectReadings(device: Device): ReadingItem[] {
  const items: ReadingItem[] = []
  const temperature = stateNumber(device, 'temperature')
  const humidity = stateNumber(device, 'humidity')
  const pm25 = stateNumber(device, 'pm25')
  const battery = stateNumber(device, 'battery')
  const powerW = stateNumber(device, 'powerW')
  const energyKwh = stateNumber(device, 'energyKwh')
  if (temperature !== null) items.push({ label: '室内温度', value: temperature.toFixed(1), unit: '°C' })
  if (humidity !== null) items.push({ label: device.category === 'humidifier' ? '目标湿度' : '相对湿度', value: String(Math.round(humidity)), unit: '%' })
  if (pm25 !== null) items.push({ label: 'PM2.5', value: String(Math.round(pm25)), unit: 'μg/m³' })
  if (battery !== null) items.push({ label: '设备电量', value: String(Math.round(battery)), unit: '%' })
  if (powerW !== null) items.push({ label: '当前功率', value: String(Math.round(device.state.power === false ? 0 : powerW)), unit: 'W' })
  if (energyKwh !== null) items.push({ label: '累计电量', value: energyKwh.toFixed(1), unit: 'kWh' })
  return items
}

export function DeviceDetailDialog() {
  const { selectedDevice, closeDevice, favoriteIds, toggleFavorite, theme, snapshot } = useApp()
  const remembered = useRef<Device | null>(null)
  if (selectedDevice) remembered.current = selectedDevice
  const device = selectedDevice ?? remembered.current
  if (!device) return null

  const meta = CATEGORY_META[device.category] ?? CATEGORY_META.other
  const favorite = favoriteIds.includes(device.id)
  const canControl = device.capabilities.some((capability) => capability.writable)
  const toolbarNote = !device.online ? '设备离线，稍后会自动同步' : canControl ? '调节会立即同步到米家' : '状态读数会随同步自动更新'
  const readings = collectReadings(device)
  const stageStyle = { '--accent': meta.accent, '--soft': meta.soft, '--deep': meta.deep, '--tint': meta.tint } as CSSProperties

  return (
    <GlassDialog open={Boolean(selectedDevice)} onOpenChange={(open) => { if (!open) closeDevice() }}>
      <GlassDialogContent dim={theme === 'dark' ? 0.62 : 0.46} tint={theme === 'dark' ? 0.95 : 0.965} blur={26} className="w-[min(66rem,calc(100vw-3rem))]! max-w-none! gap-0! overflow-hidden! rounded-[36px]! p-0!" data-testid="device-dialog">
        <div className="device-dialog__grid">
          <div className="device-dialog__stage" style={stageStyle}>
            <div className="device-dialog__stage-aura" aria-hidden="true" />
            <svg className="device-dialog__stage-rings" viewBox="0 0 360 360" fill="none" aria-hidden="true">
              <circle cx="180" cy="170" r="128" stroke="currentColor" strokeOpacity="0.18" />
              <circle cx="180" cy="170" r="94" stroke="currentColor" strokeOpacity="0.24" />
              <circle cx="180" cy="170" r="160" stroke="currentColor" strokeOpacity="0.1" strokeDasharray="3 9" />
              <path d="M18 280C76 236 133 244 190 266C250 289 302 279 360 246" stroke="currentColor" strokeOpacity="0.2" strokeLinecap="round" />
            </svg>
            <div className="device-dialog__crumb">
              <span>{device.roomName}</span><i /> <span>{meta.label}</span>
            </div>
            <div className="device-dialog__hero">
              <div className="device-dialog__glyph">
                <span className="device-dialog__glyph-glow" />
                <HugeiconsIcon icon={meta.icon} size={88} strokeWidth={1.15} />
              </div>
              <span className={'device-dialog__status' + (device.online ? '' : ' is-offline')}>
                <HugeiconsIcon icon={device.online ? Wifi01Icon : WifiOff01Icon} size={14} />
                {device.online ? '在线' : '离线'}
              </span>
            </div>
            <div className="device-dialog__title-wrap">
              <GlassDialogTitle className="device-dialog__title">{device.name}</GlassDialogTitle>
              <GlassDialogDescription className="device-dialog__desc">
                {device.roomName} · {meta.label}{device.shared ? ' · 共享设备' : ''}
              </GlassDialogDescription>
            </div>
          </div>

          <div className="device-dialog__panel">
            <div className="device-dialog__toolbar">
              <div>
                <span className="eyebrow">{canControl ? '设备控制' : '设备详情'}</span>
                <p className="device-dialog__toolbar-note">{toolbarNote}</p>
              </div>
              <div className="flex items-center gap-1.5">
                <button type="button" className="icon-button" aria-label={favorite ? '取消常用' : '设为常用'} aria-pressed={favorite} onClick={() => toggleFavorite(device.id)}>
                  <HugeiconsIcon icon={StarIcon} size={18} strokeWidth={favorite ? 2 : 1.5} style={{ color: favorite ? '#d9932f' : 'var(--ink-soft)' }} />
                </button>
                <button type="button" className="icon-button" aria-label="关闭设备详情" onClick={closeDevice} data-testid="close-device-dialog">
                  <HugeiconsIcon icon={Cancel01Icon} size={19} />
                </button>
              </div>
            </div>

            {readings.length > 0 ? (
              <div className="device-readings">
                {readings.map((item) => (
                  <div key={item.label} className="device-reading">
                    <span>{item.label}</span>
                    <b><span className="num">{item.value}</span><em>{item.unit}</em></b>
                  </div>
                ))}
              </div>
            ) : null}

            <div className="device-dialog__controls scroll-thin">
              <DeviceControls device={device} />
              <DeviceInsightPanel device={device} />
            </div>
            <div className="device-dialog__foot">
              <span className="truncate">{device.online ? (snapshot?.mode === 'demo' ? '演示数据 · 随操作变化' : '已同步最新状态') : '设备离线'}</span>
              <span>{theme === 'dark' ? '暮色模式' : '晨光模式'} · 控制即时生效</span>
            </div>
          </div>
        </div>
      </GlassDialogContent>
    </GlassDialog>
  )
}

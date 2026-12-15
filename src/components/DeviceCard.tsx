import type { CSSProperties, KeyboardEvent } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { ArrowUpRight01Icon, StarIcon } from '@hugeicons/core-free-icons'
import { Switch } from '@/components/liquid-glass/controls/Switch'
import { CATEGORY_META, getCapability, primaryStatus, stateNumber } from '@/lib/deviceMeta'
import { clamp } from '@/lib/format'
import { useApp } from '@/store/AppStore'
import type { CapabilityKey, Device } from '@/types'

const GAUGE_KEYS: Partial<Record<Device['category'], CapabilityKey>> = {
  light: 'brightness',
  curtain: 'position',
  speaker: 'volume',
  humidifier: 'humidity',
  'air-conditioner': 'targetTemp',
}

function gaugeFor(device: Device): { percent: number; label: string } | null {
  const key = GAUGE_KEYS[device.category]
  if (!key) return null
  const capability = getCapability(device, key)
  const value = stateNumber(device, key)
  if (!capability?.range || value === null) return null
  const label = capability.label
  if (device.state.power === false) return { percent: 0, label: `${label}已关闭` }
  const { min, max } = capability.range
  const percent = clamp(((value - min) / (max - min || 1)) * 100, 0, 100)
  if (key === 'targetTemp') return { percent, label: `${label} ${value}°C` }
  return { percent, label: `${label} ${Math.round(value)}%` }
}

export function DeviceCard({ device }: { device: Device }) {
  const { favoriteIds, toggleFavorite, openDevice, controlDevice, isDevicePending, theme } = useApp()
  const meta = CATEGORY_META[device.category] ?? CATEGORY_META.other
  const status = primaryStatus(device)
  const favorite = favoriteIds.includes(device.id)
  const powerCap = getCapability(device, 'power')
  const powerKnown = typeof device.state.power === 'boolean'
  const showPowerSwitch = Boolean(powerCap && device.online && powerKnown)
  const powered = device.state.power === true
  const pending = isDevicePending(device.id, 'power')
  const gauge = gaugeFor(device)
  const isMetered = device.category === 'outlet' || device.category === 'switch'
  const active = powered || ['curtain', 'sensor', 'vacuum', 'speaker'].includes(device.category) || (isMetered && typeof device.state.energyKwh === 'number')
  const cardStyle = {
    '--accent': meta.accent, '--soft': meta.soft, '--deep': meta.deep, '--tint': meta.tint,
    '--gauge-progress': `${gauge ? gauge.percent * 3.6 : 0}deg`,
  } as CSSProperties

  const onBodyKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); openDevice(device.id) }
  }

  const stateText = device.online
    ? powerKnown && powerCap
      ? powered ? '正在运行' : '已关闭'
      : device.shared ? '共享设备 · 在线' : '在线'
    : '等待重连'

  return (
    <article className={'device-card' + (device.online ? '' : ' is-offline') + (powered || active ? ' is-active' : '')} style={cardStyle} data-testid={'device-card-' + device.id}>
      <div className="device-card__glow" aria-hidden="true" />
      <div className="device-card__sheen" aria-hidden="true" />
      <button type="button" className="device-card__fav" aria-label={favorite ? '取消常用' : '设为常用'} aria-pressed={favorite} onClick={() => toggleFavorite(device.id)}>
        <HugeiconsIcon icon={StarIcon} size={16} strokeWidth={favorite ? 2 : 1.5} style={{ color: favorite ? '#d9932f' : 'var(--ink-faint)' }} />
      </button>
      <button type="button" className="device-card__body" onClick={() => openDevice(device.id)} onKeyDown={onBodyKeyDown} aria-label={`查看「${device.name}」详情`}>
        <span className="device-card__top">
          <span className="device-tile">
            <span className="device-tile__shine" aria-hidden="true" />
            <HugeiconsIcon icon={meta.icon} size={25} strokeWidth={1.55} />
            {device.online && active ? <i className="device-tile__led" /> : null}
          </span>
          <span className="device-card__ident">
            <span className="device-card__meta">{device.roomName} · {meta.label}</span>
            <span className="device-card__name">{device.name}</span>
          </span>
        </span>
        <span className="device-card__reading">
          <span className="device-card__figure">
            <span className="device-card__value">{status.value}</span>
            {status.unit ? <span className="device-card__unit">{status.unit}</span> : null}
            <span className="device-card__caption">{status.caption}</span>
          </span>
          {gauge ? (
            <span className="device-gauge" role="img" aria-label={gauge.label}>
              <span className="device-gauge__glow" aria-hidden="true" />
              <span className="device-gauge__core" aria-hidden="true" />
            </span>
          ) : null}
        </span>
      </button>
      <div className="device-card__foot">
        <span className={'device-card__state' + (device.online ? '' : ' is-offline')}>
          <i className={device.online ? (powered || active ? 'dot dot--on' : 'dot') : 'dot dot--off'} />
          {stateText}
        </span>
        {showPowerSwitch ? (
          <span title={`${device.name} 电源`}>
            <Switch label="" size="sm" color={meta.accent} theme={theme} checked={powered} disabled={pending} onChange={(checked) => { void controlDevice(device.id, 'power', checked).catch(() => {}) }} />
          </span>
        ) : (
          <button type="button" className="device-card__more" onClick={() => openDevice(device.id)}>
            查看详情 <HugeiconsIcon icon={ArrowUpRight01Icon} size={13} />
          </button>
        )}
      </div>
    </article>
  )
}

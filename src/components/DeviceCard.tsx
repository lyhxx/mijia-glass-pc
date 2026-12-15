import type { CSSProperties, KeyboardEvent } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { ArrowUpRight01Icon, StarIcon } from '@hugeicons/core-free-icons'
import { Switch } from '@/components/liquid-glass/controls/Switch'
import { CATEGORY_META, getCapability, primaryStatus } from '@/lib/deviceMeta'
import { useApp } from '@/store/AppStore'
import type { Device } from '@/types'

export function DeviceCard({ device }: { device: Device }) {
  const { favoriteIds, toggleFavorite, openDevice, controlDevice, isDevicePending, theme } = useApp()
  const meta = CATEGORY_META[device.category] ?? CATEGORY_META.other
  const status = primaryStatus(device)
  const favorite = favoriteIds.includes(device.id)
  const powerCap = getCapability(device, 'power')
  const powered = device.state.power === true
  const pending = isDevicePending(device.id, 'power')
  const cardStyle = { '--accent': meta.accent, '--soft': meta.soft, '--deep': meta.deep, '--tint': meta.tint } as CSSProperties

  const onBodyKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); openDevice(device.id) }
  }

  return (
    <article className={'device-card' + (device.online ? '' : ' is-offline')} style={cardStyle} data-testid={'device-card-' + device.id}>
      <div className="device-card__glow" aria-hidden="true" />
      <button type="button" className="device-card__fav" aria-label={favorite ? '取消常用' : '设为常用'} aria-pressed={favorite} onClick={() => toggleFavorite(device.id)}>
        <HugeiconsIcon icon={StarIcon} size={16} strokeWidth={favorite ? 2 : 1.5} style={{ color: favorite ? '#d9932f' : 'var(--ink-faint)' }} />
      </button>
      <button type="button" className="device-card__body" onClick={() => openDevice(device.id)} onKeyDown={onBodyKeyDown} aria-label={`查看「${device.name}」详情`}>
        <div className="device-card__top">
          <span className="device-tile">
            <HugeiconsIcon icon={meta.icon} size={25} strokeWidth={1.55} />
            {device.online && (powered || device.category === 'curtain' || device.category === 'sensor' || device.category === 'vacuum') ? <i className="device-tile__led" /> : null}
          </span>
          <span className="device-card__ident">
            <span className="device-card__name">{device.name}</span>
            <span className="device-card__meta">{device.roomName} · {meta.label}</span>
          </span>
        </div>
        <div className="device-card__reading">
          <span className="device-card__value">{status.value}</span>
          {status.unit ? <span className="device-card__unit">{status.unit}</span> : null}
          <span className="device-card__caption">{status.caption}</span>
        </div>
      </button>
      <div className="device-card__foot">
        <span className={'device-card__state' + (device.online ? '' : ' is-offline')}>
          <i className={device.online ? (powered || device.category === 'curtain' || device.category === 'sensor' ? 'dot dot--on' : 'dot') : 'dot dot--off'} />
          {device.online ? (powerCap ? (powered ? '正在运行' : '已关闭') : (device.shared ? '共享设备 · 在线' : '在线')) : '暂时离线'}
        </span>
        {powerCap && device.online ? (
          <span title={`${device.name} 电源`}>
            <Switch label="" size="sm" color={meta.accent} theme={theme} checked={powered} disabled={pending} onChange={(checked) => { void controlDevice(device.id, 'power', checked).catch(() => {}) }} />
          </span>
        ) : (
          <button type="button" className="device-card__more" onClick={() => openDevice(device.id)}>
            详情 <HugeiconsIcon icon={ArrowUpRight01Icon} size={13} />
          </button>
        )}
      </div>
    </article>
  )
}

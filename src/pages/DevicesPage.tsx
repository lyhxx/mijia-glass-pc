import { useMemo, useState, type CSSProperties } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { Cancel01Icon, Grid2X2Icon, InformationCircleIcon, RefreshCwIcon, Search01Icon } from '@hugeicons/core-free-icons'
import { GlassButton } from '@/components/liquid-glass'
import { DeviceCard } from '@/components/DeviceCard'
import { PageHeader } from '@/components/PageHeader'
import { useApp } from '@/store/AppStore'
import type { Device } from '@/types'

interface RoomFilter { key: string; name: string; count: number }

function buildRoomFilters(devices: Device[], roomOrder: { id: string; name: string }[]): RoomFilter[] {
  const map = new Map<string, RoomFilter>()
  for (const room of roomOrder) map.set(room.id, { key: room.id, name: room.name, count: 0 })
  for (const device of devices) {
    const key = device.roomId || device.roomName || 'unassigned'
    const existing = map.get(key)
    if (existing) existing.count += 1
    else map.set(key, { key, name: device.roomName || '未分配', count: 1 })
  }
  return [...map.values()].filter((room) => room.count > 0 || roomOrder.some((item) => item.id === room.key))
}

export function DevicesPage() {
  const { snapshot, activeHomeId, refresh, refreshing } = useApp()
  const [query, setQuery] = useState('')
  const [roomKey, setRoomKey] = useState('all')
  const [onlineOnly, setOnlineOnly] = useState(false)
  if (!snapshot) return null

  const activeHome = snapshot.homes.find((home) => home.id === activeHomeId) ?? snapshot.homes[0]
  const homeDevices = snapshot.devices.filter((device) => device.homeId === activeHome?.id)
  const rooms = activeHome?.rooms ?? []
  const roomFilters = useMemo(() => buildRoomFilters(homeDevices, rooms), [homeDevices, rooms])
  const validRoomKey = roomKey === 'all' || roomFilters.some((room) => room.key === roomKey) ? roomKey : 'all'
  const onlineCount = homeDevices.filter((device) => device.online).length

  const keyword = query.trim().toLowerCase()
  const filtered = homeDevices.filter((device) => {
    if (validRoomKey !== 'all' && (device.roomId || device.roomName || 'unassigned') !== validRoomKey) return false
    if (onlineOnly && !device.online) return false
    if (!keyword) return true
    return [device.name, device.roomName, device.model, device.category, device.homeName].some((field) => String(field || '').toLowerCase().includes(keyword))
  })

  const clearFilters = () => { setQuery(''); setRoomKey('all'); setOnlineOnly(false) }
  const hasFilters = Boolean(query.trim()) || validRoomKey !== 'all' || onlineOnly

  return (
    <div className="page devices-page" data-testid="page-devices">
      <PageHeader
        eyebrow="设备 · DEVICES"
        title={<>家里的<span className="greet-name">每一件小事</span></>}
        subtitle={<>{activeHome?.name ?? '我的家'} · 共 {homeDevices.length} 台设备，{onlineCount} 台在线。点开任意一张卡片，就能调节它的光、温度与节奏。</>}
        actions={
          <GlassButton size="lg" material="tinted" className="bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={RefreshCwIcon} />} disabled={refreshing} onClick={() => { void refresh(true, true) }}>
            {refreshing ? '正在同步…' : '同步设备'}
          </GlassButton>
        }
      />

      {snapshot.notices.length > 0 ? (
        <div className="notice-strip rise" role="status">
          <HugeiconsIcon icon={InformationCircleIcon} size={16} />
          <span>{snapshot.notices.slice(0, 2).join(' ')}</span>
        </div>
      ) : null}

      <section className="devices-toolbar panel rise" style={{ '--enter-delay': '80ms' } as CSSProperties} aria-label="设备筛选">
        <div className="device-search">
          <HugeiconsIcon icon={Search01Icon} size={18} />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索设备名称、房间或型号…"
            aria-label="搜索设备"
            data-testid="device-search"
          />
          {query ? <button type="button" aria-label="清空搜索" onClick={() => setQuery('')}><HugeiconsIcon icon={Cancel01Icon} size={15} /></button> : null}
        </div>
        <div className="devices-toolbar__meta">
          <span><b className="num">{filtered.length}</b> 台符合条件</span>
          <span className="devices-toolbar__sep" />
          <button type="button" className={'filter-toggle' + (onlineOnly ? ' is-active' : '')} aria-pressed={onlineOnly} onClick={() => setOnlineOnly((value) => !value)}>
            <i /> 仅看在线
          </button>
        </div>
      </section>

      <div className="room-pills rise" style={{ '--enter-delay': '120ms' } as CSSProperties} role="tablist" aria-label="按房间筛选">
        <button type="button" role="tab" aria-selected={validRoomKey === 'all'} className={'room-pill' + (validRoomKey === 'all' ? ' is-active' : '')} onClick={() => setRoomKey('all')}>
          全部房间 <span>{homeDevices.length}</span>
        </button>
        {roomFilters.map((room) => (
          <button key={room.key} type="button" role="tab" aria-selected={validRoomKey === room.key} className={'room-pill' + (validRoomKey === room.key ? ' is-active' : '')} onClick={() => setRoomKey(room.key)}>
            {room.name} <span>{room.count}</span>
          </button>
        ))}
      </div>

      {filtered.length > 0 ? (
        <div className="device-grid" data-testid="device-grid">
          {filtered.map((device, index) => (
            <div key={device.id} className="rise" style={{ '--enter-delay': `${Math.min(index, 9) * 38 + 140}ms` } as CSSProperties}>
              <DeviceCard device={device} />
            </div>
          ))}
        </div>
      ) : (
        <div className="panel empty-state devices-empty rise">
          <div className="empty-state__icon"><HugeiconsIcon icon={hasFilters ? Search01Icon : Grid2X2Icon} size={26} /></div>
          <strong>{hasFilters ? '没有找到匹配的设备' : '这个家还没有设备'}</strong>
          <p>{hasFilters ? '换个关键词、房间，或清除筛选再看看。' : '在米家 App 里添加设备后，点「同步设备」把它们带到这个窗口。'}</p>
          {hasFilters ? <GlassButton material="tinted" className="bg-[#173a30] text-[#fff6e4]" onClick={clearFilters}>清除筛选</GlassButton> : <GlassButton material="tinted" className="bg-[#173a30] text-[#fff6e4]" disabled={refreshing} onClick={() => { void refresh(true, true) }}>同步设备</GlassButton>}
        </div>
      )}
    </div>
  )
}

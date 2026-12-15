import type { IconSvgElement } from '@hugeicons/react'
import { HugeiconsIcon } from '@hugeicons/react'
import {
  ArrowDown01Icon, CheckIcon, DashboardCircleIcon, Grid2X2Icon, Home01Icon, Leaf01Icon,
  MagicWand01Icon, Moon02Icon, Settings02Icon, Sun01Icon, SunsetIcon,
} from '@hugeicons/core-free-icons'
import { useMemo } from 'react'
import { GlassDropdownMenu, GlassDropdownMenuContent, GlassDropdownMenuItem, GlassDropdownMenuSeparator, GlassDropdownMenuTrigger } from '@/components/liquid-glass/glass-dropdown-menu'
import { initialsOf } from '@/lib/format'
import { useApp } from '@/store/AppStore'
import type { PageKey } from '@/types'

interface NavItem { key: PageKey; label: string; icon: IconSvgElement; caption: string }

const NAV_ITEMS: NavItem[] = [
  { key: 'overview', label: '概览', icon: DashboardCircleIcon, caption: '家的此刻' },
  { key: 'devices', label: '设备', icon: Grid2X2Icon, caption: '每个房间' },
  { key: 'scenes', label: '场景', icon: MagicWand01Icon, caption: '让家先你一步' },
  { key: 'energy', label: '能耗', icon: Leaf01Icon, caption: '看得见的用电' },
  { key: 'settings', label: '设置', icon: Settings02Icon, caption: '习惯与连接' },
]

export function Sidebar() {
  const { page, setPage, snapshot, status, activeHomeId, setHomeId } = useApp()
  const activeHome = snapshot?.homes.find((home) => home.id === activeHomeId) ?? snapshot?.homes[0] ?? null
  const homeDevices = useMemo(() => snapshot?.devices.filter((device) => device.homeId === activeHome?.id) ?? [], [activeHome?.id, snapshot?.devices])
  const homeScenes = useMemo(() => snapshot?.scenes.filter((scene) => scene.homeId === activeHome?.id) ?? [], [activeHome?.id, snapshot?.scenes])

  const onlineDevices = homeDevices.filter((device) => device.online)
  const temperatureValues = onlineDevices.map((device) => device.state.temperature).filter((value): value is number => typeof value === 'number')
  const humidityValues = onlineDevices.map((device) => device.state.humidity).filter((value): value is number => typeof value === 'number')
  const temperature = temperatureValues.length ? temperatureValues.reduce((sum, value) => sum + value, 0) / temperatureValues.length : null
  const humidity = humidityValues.length ? humidityValues.reduce((sum, value) => sum + value, 0) / humidityValues.length : null
  const onlineCount = homeDevices.filter((device) => device.online).length
  const onlineRate = homeDevices.length ? Math.round((onlineCount / homeDevices.length) * 100) : 0
  const hasClimateReading = temperature !== null || humidity !== null
  const comfortLabel = homeDevices.length === 0 ? '等待设备' : !hasClimateReading ? '等待读数' : onlineRate >= 80 ? '舒适' : '部分离线'
  const accountName = status?.account?.nickname ?? '米家访客'
  const isDemo = status?.mode === 'demo'

  const counts: Partial<Record<PageKey, number>> = {
    devices: homeDevices.length,
    scenes: homeScenes.length,
  }

  return (
    <aside className="sidebar" aria-label="主导航">
      <div className="sidebar__aura" aria-hidden="true" />
      <svg className="sidebar__arcs" viewBox="0 0 230 230" fill="none" aria-hidden="true">
        <circle cx="140" cy="86" r="84" stroke="rgba(255,244,220,.34)" strokeWidth="1" />
        <circle cx="140" cy="86" r="62" stroke="rgba(255,244,220,.22)" strokeWidth="1" />
        <circle cx="140" cy="86" r="110" stroke="rgba(255,244,220,.12)" strokeWidth="1" />
        <path d="M22 208C68 152 118 142 202 130" stroke="rgba(243,179,93,.52)" strokeWidth="1.1" strokeLinecap="round" />
      </svg>
      <div className="sidebar__content">
        <div className="sidebar__label">当前家庭</div>
        <GlassDropdownMenu>
          <GlassDropdownMenuTrigger asChild>
            <button type="button" className="home-switch" aria-label="切换家庭" data-testid="home-switcher">
              <span className="home-switch__top">
                <span>MY HOME</span>
                <span className="inline-flex items-center gap-1 text-[11px] tracking-normal" style={{ color: 'var(--cream-soft)' }}>
                  切换 <HugeiconsIcon icon={ArrowDown01Icon} size={12} />
                </span>
              </span>
              <span className="home-switch__name">
                <HugeiconsIcon icon={Home01Icon} size={18} />
                {activeHome?.name ?? '等待同步'}
              </span>
              <span className="home-switch__meta">
                <i /> {activeHome ? `${activeHome.roomCount} 个房间 · ${onlineCount}/${homeDevices.length} 台在线` : '连接后显示家庭'}
              </span>
            </button>
          </GlassDropdownMenuTrigger>
          <GlassDropdownMenuContent align="start" className="w-64">
            {(snapshot?.homes ?? []).map((home) => (
              <GlassDropdownMenuItem key={home.id} onSelect={() => setHomeId(home.id)} className="justify-between">
                <span className="inline-flex items-center gap-2.5 min-w-0">
                  <HugeiconsIcon icon={Home01Icon} />
                  <span className="truncate">{home.name}</span>
                </span>
                <span className="text-xs opacity-55">{home.deviceCount} 台</span>
                {home.id === activeHomeId ? <HugeiconsIcon icon={CheckIcon} className="text-[#2f8d75]" /> : null}
              </GlassDropdownMenuItem>
            ))}
            <GlassDropdownMenuSeparator />
            <GlassDropdownMenuItem onSelect={() => setPage('settings')}>
              <HugeiconsIcon icon={Settings02Icon} /> 家庭与账号设置
            </GlassDropdownMenuItem>
          </GlassDropdownMenuContent>
        </GlassDropdownMenu>

        <nav className="sidebar__nav" aria-label="页面">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = page === item.key
            return (
              <button key={item.key} type="button" className={'nav-item' + (active ? ' is-active' : '')} aria-current={active ? 'page' : undefined} onClick={() => setPage(item.key)} data-testid={'nav-' + item.key}>
                <span className="nav-item__icon"><HugeiconsIcon icon={Icon} size={19} strokeWidth={1.7} /></span>
                <span>{item.label}</span>
                {counts[item.key] !== undefined ? <span className="nav-item__count">{String(counts[item.key]).padStart(2, '0')}</span> : null}
              </button>
            )
          })}
        </nav>

        <div className="sidebar__spacer" />

        <section className="home-pulse" aria-label="家的状态">
          <div className="home-pulse__head">
            <strong>家的呼吸</strong>
            <span className="inline-flex items-center gap-1.5">
              {temperature !== null && temperature > 26 ? <HugeiconsIcon icon={Sun01Icon} size={12} /> : temperature !== null && temperature < 20 ? <HugeiconsIcon icon={Moon02Icon} size={12} /> : <HugeiconsIcon icon={SunsetIcon} size={12} />}
              {comfortLabel}
            </span>
          </div>
          <div className="home-pulse__readings">
            <div className="home-pulse__reading">
              <b>{temperature === null ? '--' : temperature.toFixed(1)}<em>°C</em></b>
              <span>室内温度</span>
            </div>
            <div className="home-pulse__reading">
              <b>{humidity === null ? '--' : Math.round(humidity)}<em>%</em></b>
              <span>相对湿度</span>
            </div>
          </div>
          <div className="home-pulse__bar"><i style={{ width: onlineRate + '%' }} /></div>
        </section>

        <button type="button" className="account-chip" onClick={() => setPage('settings')}>
          <span className="account-chip__avatar">{initialsOf(accountName)}</span>
          <span className="account-chip__text">
            <span className="account-chip__name">{accountName}</span>
            <span className="account-chip__meta">{isDemo ? '演示空间 · 访客' : '米家账号 · 已连接'}</span>
          </span>
          <span className="account-chip__gear"><HugeiconsIcon icon={Settings02Icon} size={16} /></span>
        </button>
      </div>
    </aside>
  )
}


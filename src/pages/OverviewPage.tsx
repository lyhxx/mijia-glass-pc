import type { CSSProperties } from 'react'
import { useMemo } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import {
  ArrowRight01Icon, ArrowUpRight01Icon, Home01Icon, Leaf01Icon, Notification01Icon, PlayIcon,
  RefreshCwIcon, Search01Icon, SunCloud01Icon, ThermometerSunIcon,
} from '@hugeicons/core-free-icons'
import { GlassActionButton, GlassButton, GlassButtonGroup, GlassButtonGroupItem, GlassCard } from '@/components/liquid-glass'
import { toast } from '@/components/liquid-glass/glass-toast'
import { DeviceCard } from '@/components/DeviceCard'
import { HeroArt } from '@/components/HeroArt'
import { PageHeader } from '@/components/PageHeader'
import { dateEyebrow, formatKwh, greetingFor } from '@/lib/format'
import { sceneMeta, sceneSubtitle, stateNumber } from '@/lib/deviceMeta'
import { useApp } from '@/store/AppStore'
import type { Device, Scene } from '@/types'

const PRIORITY: Record<string, number> = { light: 1, 'air-conditioner': 2, curtain: 3, purifier: 4, humidifier: 5, outlet: 6, speaker: 7 }

function pickCommonDevices(devices: Device[], favoriteIds: string[]): Device[] {
  if (favoriteIds.length > 0) {
    const favorites = favoriteIds.map((id) => devices.find((device) => device.id === id)).filter((device): device is Device => Boolean(device))
    if (favorites.length > 0) return favorites.slice(0, 4)
  }
  return [...devices].filter((device) => device.online).sort((a, b) => (PRIORITY[a.category] ?? 50) - (PRIORITY[b.category] ?? 50)).slice(0, 4)
}

export function OverviewPage() {
  const { snapshot, activeHomeId, status, favoriteIds, setPage, refresh, refreshing, runScene, isScenePending, selectedDeviceId } = useApp()
  const now = useMemo(() => new Date(), [])
  if (!snapshot) return null

  const activeHome = snapshot.homes.find((home) => home.id === activeHomeId) ?? snapshot.homes[0]
  const homeDevices = snapshot.devices.filter((device) => device.homeId === activeHome?.id)
  const homeScenes = snapshot.scenes.filter((scene) => scene.homeId === activeHome?.id)
  const commonDevices = pickCommonDevices(homeDevices, favoriteIds)
  const onlineCount = homeDevices.filter((device) => device.online).length
  const accountName = status?.account?.nickname ?? '朋友'
  const isDemo = snapshot.mode === 'demo'

  const temperatures = homeDevices.map((device) => device.online ? stateNumber(device, 'temperature') : null).filter((value): value is number => value !== null)
  const humidities = homeDevices.map((device) => device.online ? stateNumber(device, 'humidity') : null).filter((value): value is number => value !== null)
  const pmValues = homeDevices.map((device) => device.online ? stateNumber(device, 'pm25') : null).filter((value): value is number => value !== null)
  const indoorTemp = temperatures.length ? temperatures.reduce((sum, value) => sum + value, 0) / temperatures.length : null
  const indoorHumidity = humidities.length ? humidities.reduce((sum, value) => sum + value, 0) / humidities.length : null
  const pm25 = pmValues.length ? Math.min(...pmValues) : null
  const airWord = pm25 === null ? '暂无读数' : pm25 <= 35 ? '清新' : pm25 <= 75 ? '良好' : '需要通风'
  const litLights = homeDevices.filter((device) => device.category === 'light' && device.online && device.state.power === true).length

  const hour = now.getHours()
  const morning = hour >= 5 && hour < 11
  const evening = hour >= 18 || hour < 5
  const heroTitle = morning ? <>把清晨的光，<br />留在客厅里<span className="hero-title__dot">。</span></> : evening ? <>把夜晚的灯，<br />留给想做的事<span className="hero-title__dot">。</span></> : <>把午后的光，<br />留在客厅里<span className="hero-title__dot">。</span></>
  const kicker = evening ? '夜晚时刻' : morning ? '清晨时刻' : '温馨时刻'
  const heroCopyParts = [
    litLights > 0 ? `${litLights} 盏灯正亮着` : '灯光安静地歇着',
    indoorTemp !== null ? `室内 ${indoorTemp.toFixed(1)}°C` : null,
    pm25 !== null ? `空气 ${airWord}` : null,
  ].filter(Boolean)
  const homeScene = homeScenes.find((scene) => scene.kind === 'home') ?? homeScenes.find((scene) => /回家|到家/.test(scene.name)) ?? null
  const heroDescription = heroCopyParts.join('，') + '。' + (homeScene ? '一键回家，让灯光和温度一起迎接你。' : '家中一切都在安静运行。')
  const railScenes = homeScenes.slice(0, 3)
  const dateLine = dateEyebrow(now)
  const energy = snapshot.energy
  const energyDelta = energy.previousKwh && energy.previousKwh > 0 ? Math.round(((energy.totalKwh - energy.previousKwh) / energy.previousKwh) * 100) : null
  const maxDaily = Math.max(...energy.daily.map((day) => day.kwh), 0.1)

  const showNotifications = () => {
    const notices = snapshot.notices.filter(Boolean)
    toast.info('家中一切安好', { description: notices[0] || `${onlineCount} 台设备在线，${litLights} 盏灯亮着，室内 ${indoorTemp === null ? '温度适宜' : indoorTemp.toFixed(1) + '°C'}。` })
  }

  const cardDelay = (index: number) => ({ '--enter-delay': `${100 + index * 55}ms` } as CSSProperties)

  return (
    <div className="page overview-page" data-testid="page-overview">
      <PageHeader
        eyebrow={dateLine}
        title={<>{greetingFor(now)}，<span className="greet-name">{accountName}</span></>}
        subtitle={<>{activeHome?.name ?? '我的家'} · {onlineCount} 台设备在线{onlineCount > 0 ? '，正在安静地照看这个家。' : '。'}</>}
        actions={
          <GlassButtonGroup aria-label="概览工具">
            <GlassButtonGroupItem aria-label="搜索设备" onClick={() => setPage('devices')}><HugeiconsIcon icon={Search01Icon} /></GlassButtonGroupItem>
            <GlassButtonGroupItem aria-label="同步设备" disabled={refreshing} onClick={() => { void refresh(true, true) }}><HugeiconsIcon icon={RefreshCwIcon} /></GlassButtonGroupItem>
            <GlassButtonGroupItem aria-label="查看家中动态" onClick={showNotifications}><HugeiconsIcon icon={Notification01Icon} /></GlassButtonGroupItem>
          </GlassButtonGroup>
        }
      />

      <section className="hero-panel rise" style={{ '--enter-delay': '80ms' } as CSSProperties} aria-labelledby="hero-title" data-testid="hero-panel">
        <HeroArt />
        <div className="hero-shade" aria-hidden="true" />
        <div className="hero-content">
          <div className="hero-kicker"><i /> {kicker} · {activeHome?.name ?? '我的家'}</div>
          <h2 id="hero-title" className="hero-title display-serif">{heroTitle}</h2>
          <p className="hero-desc">{heroDescription}</p>
          <div className="hero-actions">
            {homeScene ? (
              <GlassActionButton
                size="lg"
                material="tinted"
                className="bg-[#173a30] text-[#fff6e4]"
                resetAfter={5000}
                pendingLabel="正在亮灯"
                successLabel="已到家"
                errorLabel="再试一次"
                onAction={() => runScene(homeScene.id)}
              >
                一键回家
              </GlassActionButton>
            ) : (
              <GlassButton size="lg" material="tinted" className="bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={ArrowRight01Icon} />} onClick={() => setPage('scenes')}>看看场景</GlassButton>
            )}
            <GlassButton size="lg" material="tinted" className="bg-[#fff8ea]/75 text-[#2c271c]" icon={<HugeiconsIcon icon={ArrowRight01Icon} />} onClick={() => setPage('scenes')}>
              全部场景
            </GlassButton>
          </div>
          <div className="hero-footnote">
            <span><i className="hero-footnote__dot" /> {homeScenes.length} 个手动场景已就绪</span>
            <span className="hero-footnote__sep" />
            <span>{isDemo ? '演示空间 · 数字会随你的操作变化' : '数据来自米家 · 仅保存在这台电脑'}</span>
          </div>
        </div>

        <GlassCard live tint={0.74} blur={7} className="hero-climate" role="group" aria-label="室内环境">
          <div className="hero-climate__head">
            <span className="hero-climate__icon"><HugeiconsIcon icon={ThermometerSunIcon} size={18} /></span>
            <span>此刻客厅</span>
            <span className="hero-climate__live"><i /> {pm25 === null ? '暂无读数' : airWord}</span>
          </div>
          <div className="hero-climate__body">
            <div className="hero-climate__stat">
              <b className="num">{indoorTemp === null ? '—' : indoorTemp.toFixed(1)}<em>°C</em></b>
              <span>室内温度</span>
            </div>
            <div className="hero-climate__divider" />
            <div className="hero-climate__stat">
              <b className="num">{indoorHumidity === null ? '—' : Math.round(indoorHumidity)}<em>%</em></b>
              <span>相对湿度</span>
            </div>
          </div>
        </GlassCard>
      </section>

      <div className="overview-lower">
        <section className="overview-devices" aria-labelledby="common-devices-title">
          <div className="section-head rise" style={{ '--enter-delay': '140ms' } as CSSProperties}>
            <div>
              <div className="eyebrow">日常所及</div>
              <h2 id="common-devices-title" className="section-title display-serif">常用设备 <span className="latin-italic">at hand</span></h2>
            </div>
            <button type="button" className="link-quiet" onClick={() => setPage('devices')}>全部 {homeDevices.length} 台设备 <HugeiconsIcon icon={ArrowRight01Icon} size={14} /></button>
          </div>
          {commonDevices.length > 0 ? (
            <div className="overview-device-grid">
              {commonDevices.map((device, index) => (
                <div key={device.id} className="rise" style={cardDelay(index)}><DeviceCard device={device} /></div>
              ))}
            </div>
          ) : (
            <div className="panel empty-state">
              <div className="empty-state__icon"><HugeiconsIcon icon={Home01Icon} size={26} /></div>
              <strong>这个家还没有设备</strong>
              <p>{isDemo ? '演示家庭里本该有的设备还没有载入，试试刷新同步。' : '在米家 App 里添加设备并刷新同步，它们就会出现在这里。'}</p>
              <GlassButton material="tinted" className="bg-[#173a30] text-[#fff6e4]" onClick={() => { void refresh(true, true) }} disabled={refreshing}>同步设备</GlassButton>
            </div>
          )}
        </section>

        <aside className="overview-rail" aria-label="场景与能耗">
          <section className="panel rail-panel rise" style={{ '--enter-delay': '160ms' } as CSSProperties} aria-labelledby="rail-scenes-title">
            <div className="rail-panel__head">
              <div>
                <div className="eyebrow">让家先你一步</div>
                <h2 id="rail-scenes-title" className="rail-title display-serif">场景</h2>
              </div>
              <button type="button" className="link-quiet" onClick={() => setPage('scenes')}>全部 <HugeiconsIcon icon={ArrowUpRight01Icon} size={13} /></button>
            </div>
            {railScenes.length > 0 ? (
              <div className="rail-scenes">
                {railScenes.map((scene) => <RailSceneRow key={scene.id} scene={scene} pending={isScenePending(scene.id)} onRun={() => { void runScene(scene.id).catch(() => {}) }} />)}
              </div>
            ) : (
              <div className="rail-empty">
                <p>还没有手动场景。</p>
                <span>在米家 App 的「智能 → 手动控制」里创建一个，然后同步过来。</span>
              </div>
            )}
          </section>

          <section className="panel energy-mini rise" style={{ '--enter-delay': '220ms' } as CSSProperties} aria-labelledby="rail-energy-title">
            <div className="rail-panel__head">
              <div>
                <div className="eyebrow">这一周的用电</div>
                <h2 id="rail-energy-title" className="rail-title display-serif">能耗 <span className="latin-italic">in light</span></h2>
              </div>
              <button type="button" className="link-quiet" onClick={() => setPage('energy')}>洞察 <HugeiconsIcon icon={ArrowUpRight01Icon} size={13} /></button>
            </div>
            {energy.available ? (
              <>
                <div className="energy-mini__figures">
                  <div className="energy-mini__total"><b className="num">{formatKwh(energy.totalKwh)}</b><span>{energy.unit}</span></div>
                  {energyDelta !== null ? (
                    <span className={'chip ' + (energyDelta <= 0 ? 'chip--green' : 'chip--amber')}>
                      {energyDelta <= 0 ? '↓' : '↑'} {Math.abs(energyDelta)}% 较上周
                    </span>
                  ) : null}
                </div>
                <div className="energy-mini__chart" aria-hidden="true">
                  {energy.daily.map((day) => (
                    <div key={day.date} className="energy-mini__bar-wrap">
                      <div className="energy-mini__bar" style={{ height: `${Math.max(10, (day.kwh / maxDaily) * 100)}%` }} />
                      <span>{day.label}</span>
                    </div>
                  ))}
                </div>
                <div className="energy-mini__foot"><Leaf01IconWrap /> {isDemo ? '演示数据 · ' : ''}{energy.insight}</div>
              </>
            ) : (
              <div className="energy-mini__empty">
                <span className="energy-mini__empty-icon"><HugeiconsIcon icon={Leaf01Icon} size={20} /></span>
                <div><strong>能耗洞察暂不可用</strong><p>当前账号还没有可读取的能耗统计。演示空间里可以预览完整看板。</p></div>
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  )
}

function RailSceneRow({ scene, pending, onRun }: { scene: Scene; pending: boolean; onRun: () => void }) {
  const meta = sceneMeta(scene)
  return (
    <div className="rail-scene">
      <div className="rail-scene__art" style={{ background: meta.gradient, color: meta.ink }}>
        <HugeiconsIcon icon={meta.icon} size={19} strokeWidth={1.6} />
      </div>
      <div className="rail-scene__copy">
        <strong>{scene.name}</strong>
        <span>{sceneSubtitle(scene, [])}</span>
      </div>
      <GlassButton
        size="sm"
        material="tinted"
        className="w-9! px-0! bg-[#f1eadc] text-[#263229] dark:bg-white/12 dark:text-[#fff6e4]"
        aria-label={`执行场景：${scene.name}`}
        icon={<HugeiconsIcon icon={PlayIcon} />}
        disabled={pending}
        onClick={onRun}
        data-testid={'quick-scene-' + scene.id}
      />
    </div>
  )
}

function Leaf01IconWrap() {
  return <span className="energy-mini__leaf"><HugeiconsIcon icon={Leaf01Icon} size={13} /></span>
}

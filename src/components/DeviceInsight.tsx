import { useEffect, useId, useState, type CSSProperties } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { AlertCircleIcon, DropletIcon, InformationCircleIcon, ThermometerIcon, ZapIcon } from '@hugeicons/core-free-icons'
import { api } from '@/lib/api'
import { useApp } from '@/store/AppStore'
import type { ClimateInsight, Device, DeviceInsight, EnergyInsight, InsightPoint } from '@/types'

const RELEVANT_CATEGORIES = new Set(['outlet', 'switch', 'sensor'])


function kwhText(value: number | null | undefined): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—'
  return value > 0 && value < 0.01 ? '<0.01' : value.toFixed(2)
}

function metricText(value: number | null | undefined): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—'
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}

function EnergyPanel({ energy, source }: { energy: EnergyInsight; source: DeviceInsight['source'] }) {
  const maxKwh = Math.max(...energy.daily.map((day) => day.kwh), 0.01)
  const hasChart = energy.available && energy.daily.length > 0
  return (
    <section className="insight-card insight-card--energy" aria-label="用电记录">
      <div className="insight-card__head">
        <div className="insight-card__title">
          <span className="insight-card__icon"><HugeiconsIcon icon={ZapIcon} size={15} /></span>
          <div><span className="insight-eyebrow">用电记录</span><h3>每一度电，都有迹可循</h3></div>
        </div>
        {hasChart ? <span className="chip chip--soft">近 7 天</span> : null}
      </div>
      {hasChart ? (
        <>
          {energy.weekKwh !== null ? (
            <div className="insight-total" data-testid="energy-total">
              <span>七日合计</span>
              <b><span className="num">{kwhText(energy.weekKwh)}</span><em>kWh</em></b>
            </div>
          ) : null}
          <div className="insight-bars" role="img" aria-label={`近七日用电：${energy.daily.map((day) => `${day.label} ${kwhText(day.kwh)} 千瓦时`).join('，')}`}>
            {energy.daily.map((day, index) => (
              <div key={day.date} className={'insight-bar' + (index === energy.daily.length - 1 ? ' is-today' : '')}>
                <span className="insight-bar__value num">{kwhText(day.kwh)}</span>
                <div className="insight-bar__track"><i style={{ height: `${Math.max(10, (day.kwh / maxKwh) * 100)}%` }} /></div>
                <span className="insight-bar__label">{day.label}</span>
              </div>
            ))}
          </div>
          <p className="insight-card__note">{source === 'demo' ? '演示数据，仅用于预览界面效果，不代表真实用电量。' : '数据来自米家云端统计，已按该型号的官方单位倍率换算；实际电费请以当地账单为准。'}</p>
        </>
      ) : (
        <div className="insight-unavailable">
          <HugeiconsIcon icon={InformationCircleIcon} size={16} />
          <p>{energy.message || '这台设备暂时没有可读取的用电记录。'}</p>
        </div>
      )}
    </section>
  )
}

function buildSmoothPath(points: [number, number][]): string {
  if (points.length === 0) return ''
  if (points.length === 1) return `M ${points[0][0]} ${points[0][1]}`
  let d = `M ${points[0][0]} ${points[0][1]}`
  for (let index = 0; index < points.length - 1; index += 1) {
    const current = points[index]
    const next = points[index + 1]
    const previous = points[index - 1] ?? current
    const after = points[index + 2] ?? next
    const c1x = current[0] + (next[0] - previous[0]) / 6
    const c1y = current[1] + (next[1] - previous[1]) / 6
    const c2x = next[0] - (after[0] - current[0]) / 6
    const c2y = next[1] - (after[1] - current[1]) / 6
    d += ` C ${c1x.toFixed(2)} ${c1y.toFixed(2)}, ${c2x.toFixed(2)} ${c2y.toFixed(2)}, ${next[0]} ${next[1]}`
  }
  return d
}

function Sparkline({ points, color, unit }: { points: InsightPoint[]; color: string; unit: string }) {
  const gradientId = useId().replace(/[^a-zA-Z0-9_-]/g, '')
  const width = 360
  const height = 72
  const padY = 9
  const values = points.map((point) => point.value)
  const rawMin = Math.min(...values)
  const rawMax = Math.max(...values)
  const spread = rawMax - rawMin || 1
  const min = rawMin - spread * 0.12
  const max = rawMax + spread * 0.12
  const coords: [number, number][] = points.map((point, index) => [
    (index / Math.max(points.length - 1, 1)) * width,
    padY + (1 - (point.value - min) / (max - min)) * (height - padY * 2),
  ])
  const line = buildSmoothPath(coords)
  const area = `${line} L ${width} ${height} L 0 ${height} Z`
  return (
    <svg className="sparkline" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" role="img" aria-label={`${unit} 变化曲线，最低 ${rawMin}${unit}，最高 ${rawMax}${unit}`}>
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.30" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      {[0.25, 0.5, 0.75].map((ratio) => (
        <line key={ratio} x1="0" x2={width} y1={height * ratio} y2={height * ratio} stroke="var(--line)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
      ))}
      <path d={area} fill={`url(#${gradientId})`} />
      <path d={line} fill="none" stroke={color} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
      {coords.length > 0 ? <circle cx={coords[coords.length - 1][0]} cy={coords[coords.length - 1][1]} r="3" fill={color} stroke="var(--paper)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" /> : null}
    </svg>
  )
}

function ClimateMetric({ title, metric, color, icon }: { title: string; metric: ClimateInsight; color: string; icon: typeof ThermometerIcon }) {
  const style = { '--metric-color': color } as CSSProperties
  const points = metric.points
  return (
    <div className="climate-metric" style={style}>
      <div className="climate-metric__head">
        <span className="climate-metric__icon"><HugeiconsIcon icon={icon} size={16} /></span>
        <div className="climate-metric__current"><span>{title}</span></div>
        {metric.available ? (
          <div className="climate-metric__range">
            <span>最低 <b className="num">{metricText(metric.minimum)}</b>{metric.unit}</span>
            <span>平均 <b className="num">{metricText(metric.average)}</b>{metric.unit}</span>
            <span>最高 <b className="num">{metricText(metric.maximum)}</b>{metric.unit}</span>
          </div>
        ) : null}
      </div>
      {metric.available && points.length > 1 ? (
        <>
          <Sparkline points={points} color={color} unit={metric.unit} />
          <div className="climate-metric__axis"><span>{points[0]?.label}</span><span>{points[Math.floor(points.length / 2)]?.label}</span><span>{points[points.length - 1]?.label}</span></div>
        </>
      ) : (
        <div className="insight-unavailable">
          <HugeiconsIcon icon={InformationCircleIcon} size={16} />
          <p>{metric.message || '暂无历史数据，当前读数仍会正常显示。'}</p>
        </div>
      )}
    </div>
  )
}

function ClimatePanel({ temperature, humidity, source }: { temperature: ClimateInsight | null; humidity: ClimateInsight | null; source: DeviceInsight['source'] }) {
  const all = [
    temperature ? { title: '室内温度', metric: temperature, color: '#d47a3f', icon: ThermometerIcon } : null,
    humidity ? { title: '相对湿度', metric: humidity, color: '#3f8f9a', icon: DropletIcon } : null,
  ].filter((item): item is { title: string; metric: ClimateInsight; color: string; icon: typeof ThermometerIcon } => item !== null)
  const available = all.filter((item) => item.metric.available)
  if (available.length === 0) {
    const message = temperature?.message || humidity?.message || '这台设备目前只上报实时读数，暂时没有可展示的历史数据。'
    return (
      <section className="insight-card insight-card--climate" aria-label="环境历史">
        <div className="insight-card__head">
          <div className="insight-card__title">
            <span className="insight-card__icon insight-card__icon--humid"><HugeiconsIcon icon={DropletIcon} size={15} /></span>
            <div><span className="insight-eyebrow">环境记录</span><h3>历史曲线暂不可用</h3></div>
          </div>
        </div>
        <div className="insight-unavailable">
          <HugeiconsIcon icon={InformationCircleIcon} size={16} />
          <p>{message} 当前温湿度仍会随同步更新；这里不会用演示数值冒充真实历史。</p>
        </div>
      </section>
    )
  }
  return (
    <section className="insight-card insight-card--climate" aria-label="温湿度历史">
      <div className="insight-card__head">
        <div className="insight-card__title">
          <span className="insight-card__icon insight-card__icon--humid"><HugeiconsIcon icon={DropletIcon} size={15} /></span>
          <div><span className="insight-eyebrow">环境记录</span><h3>过去 24 小时，家里的呼吸</h3></div>
        </div>
        <span className="chip chip--soft">每小时记录</span>
      </div>
      <div className="climate-metrics">
        {available.map((item) => <ClimateMetric key={item.title} title={item.title} metric={item.metric} color={item.color} icon={item.icon} />)}
      </div>
      <p className="insight-card__note">{source === 'demo' ? '演示数据，仅用于预览历史曲线。' : (available.length < all.length ? '仅展示米家返回了历史数据的指标；' : '') + '历史来自米家统计接口，当前读数会随同步实时更新。'}</p>
    </section>
  )
}

export function DeviceInsightPanel({ device }: { device: Device }) {
  const { theme } = useApp()
  const [data, setData] = useState<DeviceInsight | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const relevant = RELEVANT_CATEGORIES.has(device.category)
  const stateKey = `${String(device.state.power ?? '')}|${String(device.state.powerW ?? '')}`

  useEffect(() => {
    let alive = true
    setLoading(true)
    setError(null)
    void api.insights(device.id).then((next) => {
      if (!alive) return
      setData(next)
      setLoading(false)
    }).catch(() => {
      if (!alive) return
      setData(null)
      setError('暂时没有读到这台设备的历史记录，请稍后再试。')
      setLoading(false)
    })
    return () => { alive = false }
  }, [device.id, stateKey])

  const hasClimate = Boolean(data && (data.temperature !== null || data.humidity !== null))
  const showEnergy = device.category === 'outlet' || device.category === 'switch' || Boolean(data?.energy.available)
  const showAnything = relevant || hasClimate || showEnergy
  const style = { '--insight-surface': theme === 'dark' ? 'rgba(255,246,228,.045)' : 'rgba(255,255,255,.46)' } as CSSProperties

  if (!showAnything) return null
  const loadingRelevant = loading && !data
  return (
    <div className="device-insights" style={style} data-testid="device-insights">
      {loadingRelevant ? (
        <div className="insight-card insight-loading"><span className="spinner" /> 正在读取用电与环境记录…</div>
      ) : error ? (
        <div className="insight-card insight-error"><HugeiconsIcon icon={AlertCircleIcon} size={17} /><p>{error}</p></div>
      ) : (
        <>
          {showEnergy && data?.energy ? <EnergyPanel energy={data.energy} source={data.source} /> : null}
          {hasClimate && data ? <ClimatePanel temperature={data.temperature} humidity={data.humidity} source={data.source} /> : null}
        </>
      )}
    </div>
  )
}

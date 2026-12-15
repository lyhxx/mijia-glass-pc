import type { CSSProperties } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { ArrowRight01Icon, ChartAreaIcon, Leaf01Icon, RefreshCwIcon, SolarPanelIcon, SparklesIcon, ZapIcon } from '@hugeicons/core-free-icons'
import { GlassButton, GlassCard } from '@/components/liquid-glass'
import { PageHeader } from '@/components/PageHeader'
import { CATEGORY_META, energyColor } from '@/lib/deviceMeta'
import { formatKwh } from '@/lib/format'
import { useApp } from '@/store/AppStore'

export function EnergyPage() {
  const { snapshot, setPage, enterDemo, enteringDemo, refresh, refreshing } = useApp()
  if (!snapshot) return null
  const energy = snapshot.energy
  const isDemo = snapshot.mode === 'demo'

  if (!energy.available) {
    return (
      <div className="page energy-page" data-testid="page-energy">
        <PageHeader
          eyebrow="能耗 · ENERGY"
          title={<>看见每一度电的<span className="greet-name">去向</span></>}
          subtitle="把看不见的用电，变成可以读懂的日常。"
        />
        <div className="panel energy-unavailable rise" style={{ '--enter-delay': '70ms' } as CSSProperties}>
          <div className="energy-unavailable__art" aria-hidden="true">
            <span className="energy-unavailable__ring energy-unavailable__ring--a" />
            <span className="energy-unavailable__ring energy-unavailable__ring--b" />
            <span className="energy-unavailable__ring energy-unavailable__ring--c" />
            <span className="energy-unavailable__icon"><HugeiconsIcon icon={Leaf01Icon} size={34} strokeWidth={1.4} /></span>
          </div>
          <div className="energy-unavailable__copy">
            <div className="eyebrow">真实的电量账本</div>
            <h2 className="display-serif">能耗洞察，暂时还没有数据</h2>
            <p>当前版本优先把设备与场景控制做稳，还没有为这个米家账号读取能耗统计。你可以先在演示空间里预览完整的能耗看板，看看它在这里的样子。</p>
            <div className="energy-unavailable__actions">
              <GlassButton size="lg" material="tinted" className="bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={ArrowRight01Icon} />} disabled={enteringDemo} onClick={() => { void enterDemo().catch(() => {}) }}>
                {enteringDemo ? '正在布置演示空间…' : '预览演示能耗'}
              </GlassButton>
              <GlassButton size="lg" onClick={() => setPage('overview')}>返回概览</GlassButton>
            </div>
            <span className="energy-unavailable__note">演示里的数字只用于展示界面，不代表这个账号的真实用电。</span>
          </div>
        </div>
      </div>
    )
  }

  const daily = energy.daily
  const total = energy.totalKwh
  const previous = energy.previousKwh
  const delta = previous && previous > 0 ? Math.round(((total - previous) / previous) * 100) : null
  const saved = previous !== null ? previous - total : null
  const average = daily.length ? total / daily.length : 0
  const peak = daily.reduce((best, day) => (day.kwh > best.kwh ? day : best), daily[0] ?? { label: '—', date: '', kwh: 0 })
  const maxKwh = Math.max(...daily.map((day) => day.kwh), 0.1)
  const breakdownTotal = energy.breakdown.reduce((sum, item) => sum + item.kwh, 0) || 1

  return (
    <div className="page energy-page" data-testid="page-energy">
      <PageHeader
        eyebrow="能耗 · ENERGY"
        title={<>看见每一度电的<span className="greet-name">去向</span></>}
        subtitle="不是冷冰冰的数字，而是这个家生活节奏的另一种写法。"
        actions={
          <GlassButton size="lg" material="tinted" className="bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={RefreshCwIcon} />} disabled={refreshing} onClick={() => { void refresh(true, true) }}>
            {refreshing ? '正在同步…' : '刷新数据'}
          </GlassButton>
        }
      />

      <div className="energy-top">
        <section className="energy-total rise" style={{ '--enter-delay': '70ms' } as CSSProperties} aria-label="本周用电概览">
          <div className="energy-total__glow" aria-hidden="true" />
          <div className="energy-total__top">
            <span className="eyebrow">本周用电 · THIS WEEK</span>
            {isDemo ? <span className="chip chip--soft">演示数据</span> : null}
          </div>
          <div className="energy-total__figure"><b className="num">{formatKwh(total)}</b><span>{energy.unit}</span></div>
          <div className="energy-total__compare">
            {delta !== null ? (
              <span className={'chip ' + (delta <= 0 ? 'chip--green' : 'chip--amber')}>{delta <= 0 ? '↓' : '↑'} {Math.abs(delta)}% 较上周</span>
            ) : null}
            {saved !== null ? <span>{saved >= 0 ? `比上周少用了 ${formatKwh(Math.abs(saved))} ${energy.unit}` : `比上周多用了 ${formatKwh(Math.abs(saved))} ${energy.unit}`}</span> : null}
          </div>
          <div className="energy-total__foot">
            <span><i /> 数据随家中的每一次开关而变化</span>
            <span className="latin-italic">small choices, softer living</span>
          </div>
        </section>

        <div className="energy-stats">
          <section className="panel energy-stat rise" style={{ '--enter-delay': '110ms' } as CSSProperties}>
            <span className="energy-stat__icon"><HugeiconsIcon icon={SolarPanelIcon} size={19} /></span>
            <span className="energy-stat__label">日均用电</span>
            <b className="num">{formatKwh(average)}<em>{energy.unit}</em></b>
            <span className="energy-stat__sub">过去 {daily.length} 天平均</span>
          </section>
          <section className="panel energy-stat rise" style={{ '--enter-delay': '150ms' } as CSSProperties}>
            <span className="energy-stat__icon"><HugeiconsIcon icon={ZapIcon} size={19} /></span>
            <span className="energy-stat__label">用电高峰</span>
            <b className="num">{formatKwh(peak.kwh)}<em>{energy.unit}</em></b>
            <span className="energy-stat__sub">{peak.label}是用电最多的一天</span>
          </section>
        </div>
      </div>

      <div className="energy-lower">
        <section className="panel energy-chart rise" style={{ '--enter-delay': '180ms' } as CSSProperties} aria-labelledby="energy-chart-title">
          <div className="energy-panel-head">
            <div>
              <div className="eyebrow">每天的节奏</div>
              <h2 id="energy-chart-title" className="section-title display-serif">一周用电 <span className="latin-italic">rhythm</span></h2>
            </div>
            <div className="energy-legend"><i /><span>每日用电量</span><span className="energy-legend__sep" /><i className="is-peak" /><span>高峰日</span></div>
          </div>
          <div className="energy-chart__body" role="img" aria-label={`七日用电量：${daily.map((day) => `${day.label}${formatKwh(day.kwh)}千瓦时`).join('，')}`}>
            <div className="energy-chart__axis" aria-hidden="true"><span>{formatKwh(maxKwh)}</span><span>{formatKwh(maxKwh / 2)}</span><span>0</span></div>
            <div className="energy-chart__plot">
              <div className="energy-chart__grid" aria-hidden="true" />
              {daily.map((day) => {
                const isPeak = day.date === peak.date
                return (
                  <div key={day.date} className="energy-bar" data-peak={isPeak ? 'true' : 'false'}>
                    <span className="energy-bar__value num">{formatKwh(day.kwh)}</span>
                    <div className="energy-bar__track">
                      <div className="energy-bar__fill" style={{ height: `${Math.max(6, (day.kwh / maxKwh) * 100)}%` }} />
                    </div>
                    <span className="energy-bar__day">{day.label}</span>
                  </div>
                )
              })}
            </div>
          </div>
        </section>

        <div className="energy-side">
          <section className="panel energy-breakdown rise" style={{ '--enter-delay': '220ms' } as CSSProperties} aria-labelledby="energy-breakdown-title">
            <div className="energy-panel-head">
              <div>
                <div className="eyebrow">谁在用电</div>
                <h2 id="energy-breakdown-title" className="section-title display-serif">用电构成 <span className="latin-italic">by device</span></h2>
              </div>
            </div>
            <div className="breakdown-list">
              {energy.breakdown.map((item) => {
                const meta = CATEGORY_META[item.category] ?? CATEGORY_META.other
                const percent = Math.round((item.kwh / breakdownTotal) * 100)
                const color = energyColor(item)
                return (
                  <div key={item.name} className="breakdown-row">
                    <span className="breakdown-row__icon" style={{ background: meta.tint, color: meta.deep }}><HugeiconsIcon icon={meta.icon} size={18} strokeWidth={1.6} /></span>
                    <div className="breakdown-row__main">
                      <div className="breakdown-row__head"><strong>{item.name}</strong><span><b className="num">{formatKwh(item.kwh)}</b> {energy.unit} · {percent}%</span></div>
                      <div className="breakdown-row__track"><i style={{ width: `${percent}%`, background: color }} /></div>
                    </div>
                  </div>
                )
              })}
            </div>
          </section>

          <section className="energy-insight rise" style={{ '--enter-delay': '260ms' } as CSSProperties} aria-label="能耗洞察">
            <div className="energy-insight__head"><span><HugeiconsIcon icon={SparklesIcon} size={15} /> 流光洞察</span><span className="latin-italic">a softer note</span></div>
            <p>{energy.insight}</p>
            <div className="energy-insight__foot"><HugeiconsIcon icon={Leaf01Icon} size={15} /><span>{isDemo ? '演示能耗数据 · 仅用于界面预览' : energy.insight ? '基于米家能耗统计生成' : ''}</span></div>
          </section>
        </div>
      </div>
      <p className="energy-disclaimer"><HugeiconsIcon icon={ChartAreaIcon} size={14} /> 能耗由设备统计估算而来，实际电费请以当地账单为准。{isDemo ? ' 当前为演示数据。' : ''}</p>
    </div>
  )
}

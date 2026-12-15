import type { CSSProperties } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { InformationCircleIcon, MagicWand01Icon, PlayIcon, RefreshCwIcon } from '@hugeicons/core-free-icons'
import { GlassButton } from '@/components/liquid-glass'
import { PageHeader } from '@/components/PageHeader'
import { sceneMeta, sceneSubtitle } from '@/lib/deviceMeta'
import { useApp } from '@/store/AppStore'
import type { Scene } from '@/types'

function SceneCard({ scene, index }: { scene: Scene; index: number }) {
  const { runScene, isScenePending, snapshot } = useApp()
  const meta = sceneMeta(scene)
  const pending = isScenePending(scene.id)
  const isDemo = snapshot?.mode === 'demo'
  const darkScene = scene.kind === 'movie' || scene.kind === 'sleep'
  const style = { '--gradient': meta.gradient, '--ink': meta.ink, '--soft': meta.soft, '--btn-bg': darkScene ? '#fff7ea' : meta.soft, '--btn-ink': darkScene ? '#332943' : meta.ink, '--enter-delay': `${90 + index * 50}ms` } as CSSProperties
  return (
    <article className="scene-card rise" style={style} data-kind={scene.kind} data-testid={'scene-card-' + scene.id}>
      <div className="scene-card__orb" aria-hidden="true" />
      <svg className="scene-card__lines" viewBox="0 0 360 240" fill="none" aria-hidden="true">
        <circle cx="300" cy="40" r="102" stroke="currentColor" strokeOpacity="0.16" />
        <circle cx="300" cy="40" r="74" stroke="currentColor" strokeOpacity="0.13" />
        <circle cx="300" cy="40" r="136" stroke="currentColor" strokeOpacity="0.08" />
        <path d="M-20 212C65 162 133 192 206 213C264 229 318 220 390 187" stroke="currentColor" strokeOpacity="0.16" strokeLinecap="round" />
      </svg>
      <div className="scene-card__inner">
        <div className="scene-card__top">
          <span className="scene-card__icon"><HugeiconsIcon icon={meta.icon} size={24} strokeWidth={1.55} /></span>
          <span className="scene-card__count">{String(index + 1).padStart(2, '0')}</span>
        </div>
        <div className="scene-card__copy">
          <div className="scene-card__eyebrow"><span>{meta.label}时刻</span><i /><span>{scene.homeName}</span></div>
          <h2 className="scene-card__title display-serif">{scene.name}</h2>
          <p className="scene-card__desc">{scene.kind === 'automation' ? sceneSubtitle(scene, snapshot?.devices ?? []) : meta.description}</p>
        </div>
        <div className="scene-card__foot">
          <span className="scene-card__hint">{isDemo ? '演示场景' : '米家手动场景'}</span>
          <GlassButton
            size="lg"
            material="tinted"
            className="scene-action"
            icon={<HugeiconsIcon icon={PlayIcon} />}
            disabled={pending}
            onClick={() => { void runScene(scene.id).catch(() => {}) }}
            data-testid={'run-scene-' + scene.id}
          >
            {pending ? '正在执行…' : '执行场景'}
          </GlassButton>
        </div>
      </div>
    </article>
  )
}

export function ScenesPage() {
  const { snapshot, activeHomeId, refresh, refreshing, setPage } = useApp()
  if (!snapshot) return null
  const activeHome = snapshot.homes.find((home) => home.id === activeHomeId) ?? snapshot.homes[0]
  const scenes = snapshot.scenes.filter((scene) => scene.homeId === activeHome?.id)
  const isDemo = snapshot.mode === 'demo'

  return (
    <div className="page scenes-page" data-testid="page-scenes">
      <PageHeader
        eyebrow="场景 · SCENES"
        title={<>让家，<span className="greet-name">先你一步</span></>}
        subtitle={<>一盏灯的变化，就是一整天的情绪。把灯光、温度与帘影编排成一个按键，回家或入睡，都只需要轻轻一点。</>}
        actions={
          <GlassButton size="lg" material="tinted" className="bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={RefreshCwIcon} />} disabled={refreshing} onClick={() => { void refresh(true, true) }}>
            {refreshing ? '正在同步…' : '同步场景'}
          </GlassButton>
        }
      />

      <div className="scene-note rise" style={{ '--enter-delay': '60ms' } as CSSProperties}>
        <span className="scene-note__icon"><HugeiconsIcon icon={MagicWand01Icon} size={17} /></span>
        <p>这里展示米家 App 里已经创建好的<strong>手动场景</strong>。{isDemo ? '演示空间里的示例场景会真的改变设备状态；切换家庭还能看到更多。' : '新增或编排场景，请先在米家 App 的「智能 → 手动控制」里完成，再回来同步。'}</p>
        <span className="chip chip--soft">{scenes.length} 个场景</span>
      </div>

      {scenes.length > 0 ? (
        <div className="scene-grid">
          {scenes.map((scene, index) => <SceneCard key={scene.id} scene={scene} index={index} />)}
        </div>
      ) : (
        <div className="panel empty-state scenes-empty rise">
          <div className="empty-state__icon"><HugeiconsIcon icon={MagicWand01Icon} size={26} /></div>
          <strong>还没有手动场景</strong>
          <p>在米家 App 的「智能 → 手动控制」里创建一个场景，然后回到这里点「同步场景」。它会带着家里的灯光和温度一起出现。</p>
          <GlassButton material="tinted" className="bg-[#173a30] text-[#fff6e4]" disabled={refreshing} onClick={() => { void refresh(true, true) }}>同步场景</GlassButton>
        </div>
      )}

      <div className="scene-footnote">
        <HugeiconsIcon icon={InformationCircleIcon} size={14} />
        <span>场景控制由 mijiaAPI 的「执行手动场景」接口提供；自动化（带触发条件）仍由米家云端照常运行。</span>
      </div>
    </div>
  )
}

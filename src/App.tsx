import { useEffect, useState } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { RefreshCwIcon } from '@hugeicons/core-free-icons'
import { GlassButton } from '@/components/liquid-glass'
import { GlassToaster } from '@/components/liquid-glass/glass-toast'
import { AmbientBackground } from '@/components/AmbientBackground'
import { BrandGlyph } from '@/components/BrandGlyph'
import { ConnectScreen } from '@/components/ConnectScreen'
import { DeviceDetailDialog } from '@/components/DeviceDetailDialog'
import { QRLoginDialog } from '@/components/QRLoginDialog'
import { Sidebar } from '@/components/Sidebar'
import { TitleBar } from '@/components/TitleBar'
import { DevicesPage } from '@/pages/DevicesPage'
import { EnergyPage } from '@/pages/EnergyPage'
import { OverviewPage } from '@/pages/OverviewPage'
import { ScenesPage } from '@/pages/ScenesPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { AppProvider, useApp } from '@/store/AppStore'

function BootSplash() {
  return (
    <div className="boot-splash" role="status" aria-live="polite">
      <BrandGlyph className="boot-splash__glyph" />
      <div className="boot-splash__copy">
        <strong className="display-serif">米家桌面 <span className="latin-italic">· 流光</span></strong>
        <span><i className="spinner" /> 正在点亮你的家…</span>
      </div>
    </div>
  )
}

function BootError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="boot-splash boot-splash--error" role="alert">
      <BrandGlyph className="boot-splash__glyph" />
      <div className="boot-splash__copy">
        <strong className="display-serif">家里的灯，暂时还没亮起来</strong>
        <p>{message}</p>
        <div className="boot-splash__actions">
          <GlassButton size="lg" material="tinted" className="bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={RefreshCwIcon} />} onClick={onRetry}>再试一次</GlassButton>
        </div>
        <span className="boot-splash__hint">如果仍然无法连接，请关闭应用后重新打开，或查看 README 的故障排查。</span>
      </div>
    </div>
  )
}

function AppContent() {
  const { booting, bootError, status, snapshot, page, bootstrap } = useApp()
  const [backendStopped, setBackendStopped] = useState(false)
  const desktop = typeof window !== 'undefined' ? window.mijiaDesktop : undefined

  useEffect(() => {
    if (!desktop) return
    return desktop.app.onBackendStopped(() => setBackendStopped(true))
  }, [desktop])

  // 入场动画只属于挂载时的一次演出：动画结束后标记元素，后续快照刷新或重渲染
  // 不能再让同一张卡片重新播动画。切换页面会创建新节点，入场仍会正常播放。
  useEffect(() => {
    const handleAnimationEnd = (event: AnimationEvent) => {
      const target = event.target
      if (event.animationName === 'rise-in' && target instanceof HTMLElement && target.classList.contains('rise')) {
        target.dataset.entered = 'true'
      }
    }
    document.addEventListener('animationend', handleAnimationEnd, true)
    return () => document.removeEventListener('animationend', handleAnimationEnd, true)
  }, [])

  if (booting) return <BootSplash />
  if (bootError) return <BootError message={bootError} onRetry={() => { void bootstrap() }} />
  if (!status || status.mode === 'welcome' || !snapshot) return <ConnectScreen />

  return (
    <>
      <div className="app-body">
        <Sidebar />
        <main className="main-view" key={page} data-testid="main-view">
          {page === 'overview' ? <OverviewPage /> : null}
          {page === 'devices' ? <DevicesPage /> : null}
          {page === 'scenes' ? <ScenesPage /> : null}
          {page === 'energy' ? <EnergyPage /> : null}
          {page === 'settings' ? <SettingsPage /> : null}
        </main>
      </div>
      {backendStopped ? (
        <div className="fatal-overlay" role="alertdialog" aria-modal="true" aria-label="本地服务已停止">
          <div className="fatal-overlay__panel panel-strong">
            <div className="eyebrow">连接中断</div>
            <h2 className="display-serif">本地服务意外停止了</h2>
            <p>你的账号与设备没有被改动。请关闭并重新打开米家桌面，它会自动恢复连接。</p>
            <GlassButton material="tinted" className="bg-[#173a30] text-[#fff6e4]" onClick={() => { void desktop?.windowControls.close() }}>关闭应用</GlassButton>
          </div>
        </div>
      ) : null}
    </>
  )
}

export default function App() {
  return (
    <AppProvider>
      <AmbientBackground />
      <div className="app-frame">
        <TitleBar />
        <AppContent />
        <DeviceDetailDialog />
        <QRLoginDialog />
        <GlassToaster
          side="bottom"
          align="end"
          offset={22}
          title="通知"
          labels={{ less: '收起', clear: '全部清除' }}
          aria-label="通知"
        />
      </div>
    </AppProvider>
  )
}

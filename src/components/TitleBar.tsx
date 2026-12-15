import { useEffect, useState } from 'react'
import { useApp } from '@/store/AppStore'
import { BrandGlyph } from './BrandGlyph'
import { APP_VERSION } from '@/lib/version'

function WindowButton({ label, onClick, danger = false, children }: { label: string; onClick: () => void; danger?: boolean; children: React.ReactNode }) {
  return (
    <button type="button" aria-label={label} title={label} onClick={onClick} className={'window-btn' + (danger ? ' window-btn--close' : '')}>
      {children}
    </button>
  )
}

export function TitleBar() {
  const { status, snapshot, booting } = useApp()
  const desktop = typeof window !== 'undefined' ? window.mijiaDesktop : undefined
  const [maximized, setMaximized] = useState(false)

  useEffect(() => {
    if (!desktop) return
    let alive = true
    void desktop.windowControls.isMaximized().then((value) => { if (alive) setMaximized(value) })
    const off = desktop.windowControls.onMaximizedChange(setMaximized)
    return () => { alive = false; off() }
  }, [desktop])

  const mode = status?.mode ?? 'welcome'
  let pillText = '本地服务准备中 · 请稍候'
  let dotClass = 'connection-dot connection-dot--offline'
  if (!booting && status) {
    if (mode === 'demo') { pillText = '演示空间 · 数据只留在这台电脑'; dotClass = 'connection-dot connection-dot--demo' }
    else if (mode === 'real') { pillText = snapshot ? `米家已连接 · ${snapshot.devices.length} 台设备` : '米家已连接 · 正在同步'; dotClass = 'connection-dot' }
    else { pillText = '尚未连接 · 本地服务已就绪'; dotClass = 'connection-dot connection-dot--offline' }
  }

  return (
    <header className="titlebar" onDoubleClick={() => { if (desktop) void desktop.windowControls.toggleMaximize() }}>
      <div className="titlebar__brand">
        <BrandGlyph className="brand-glyph" />
        <span className="titlebar__name">米家桌面</span>
        <span className="titlebar__divider" />
        <span className="titlebar__edition">流光</span>
        <span className="titlebar__version" title={`米家桌面 · 流光 v${APP_VERSION}`}>v{APP_VERSION}</span>
      </div>
      <div className="titlebar__center">
        <span className="connection-pill" data-testid="connection-pill">
          <i className={dotClass} />
          {pillText}
        </span>
      </div>
      <div className="window-actions">
        {desktop ? (
          <>
            <WindowButton label="最小化" onClick={() => { void desktop.windowControls.minimize() }}>
              <svg width="11" height="11" viewBox="0 0 11 11" fill="none" aria-hidden="true"><path d="M1.5 5.5h8" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" /></svg>
            </WindowButton>
            <WindowButton label={maximized ? '还原窗口' : '最大化'} onClick={() => { void desktop.windowControls.toggleMaximize() }}>
              {maximized ? (
                <svg width="11" height="11" viewBox="0 0 11 11" fill="none" aria-hidden="true"><rect x="1.6" y="3.3" width="6.1" height="6.1" rx="1.1" stroke="currentColor" strokeWidth="1.1" /><path d="M3.7 3.1V2.4c0-.6.4-1 1-1h3.9c.6 0 1 .4 1 1v3.9c0 .6-.4 1-1 1h-.7" stroke="currentColor" strokeWidth="1.1" /></svg>
              ) : (
                <svg width="11" height="11" viewBox="0 0 11 11" fill="none" aria-hidden="true"><rect x="1.8" y="1.8" width="7.4" height="7.4" rx="1.2" stroke="currentColor" strokeWidth="1.15" /></svg>
              )}
            </WindowButton>
            <WindowButton label="关闭" danger onClick={() => { void desktop.windowControls.close() }}>
              <svg width="11" height="11" viewBox="0 0 11 11" fill="none" aria-hidden="true"><path d="M2 2l7 7M9 2L2 9" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" /></svg>
            </WindowButton>
          </>
        ) : (
          <span className="chip chip--soft mr-2">浏览器预览</span>
        )}
      </div>
    </header>
  )
}

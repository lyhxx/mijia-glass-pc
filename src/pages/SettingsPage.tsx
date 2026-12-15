import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import {
  ArrowUpRight01Icon, CheckmarkCircle02Icon, ExternalLinkIcon, Leaf01Icon, Logout05Icon, Moon02Icon,
  QrCodeIcon, RefreshCwIcon, Settings02Icon, Shield01Icon, Sun01Icon,
} from '@hugeicons/core-free-icons'
import { toast } from '@/components/liquid-glass/glass-toast'
import { GlassButton, GlassTabs } from '@/components/liquid-glass'
import { Switch } from '@/components/liquid-glass/controls/Switch'
import { GlassSelect } from '@/components/liquid-glass/glass-select'
import { BrandGlyph } from '@/components/BrandGlyph'
import { PageHeader } from '@/components/PageHeader'
import { initialsOf } from '@/lib/format'
import { APP_VERSION } from '@/lib/version'
import { useApp } from '@/store/AppStore'
import type { ThemeMode } from '@/types'

function SettingsRow({ title, description, children }: { title: string; description?: ReactNode; children: ReactNode }) {
  return (
    <div className="settings-row">
      <div className="settings-row__copy">
        <strong>{title}</strong>
        {description ? <span>{description}</span> : null}
      </div>
      <div className="settings-row__control">{children}</div>
    </div>
  )
}

export function SettingsPage() {
  const {
    status, snapshot, theme, setTheme, ambientMotion, setAmbientMotion, refreshSeconds, setRefreshSeconds,
    refresh, refreshing, logout, leaveDemo, openLogin, enterDemo, enteringDemo, setPage,
  } = useApp()
  const desktop = typeof window !== 'undefined' ? window.mijiaDesktop : undefined
  const [autoLaunch, setAutoLaunch] = useState(false)
  const [autoLaunchBusy, setAutoLaunchBusy] = useState(false)
  const [appVersion, setAppVersion] = useState(status?.version || APP_VERSION)
  const isDemo = status?.mode === 'demo'
  const isReal = status?.mode === 'real'
  const account = status?.account
  const accountName = account?.nickname ?? (isDemo ? '演示访客' : '米家账号')

  useEffect(() => {
    if (!desktop) return
    let alive = true
    void desktop.app.getInfo().then((info) => { if (alive) setAppVersion(info.version) }).catch(() => {})
    void desktop.app.getAutoLaunch().then((value) => { if (alive) setAutoLaunch(value) }).catch(() => {})
    return () => { alive = false }
  }, [desktop])

  const toggleAutoLaunch = async (next: boolean) => {
    if (!desktop) return
    setAutoLaunchBusy(true)
    try {
      const actual = await desktop.app.setAutoLaunch(next)
      setAutoLaunch(actual)
      toast.success(actual ? '已开启开机自启动' : '已关闭开机自启动', { description: actual ? '下次登录 Windows 后会自动打开米家桌面。' : '之后可以随时在这里重新开启。' })
    } catch {
      toast.error('设置没有生效', { description: '系统没有允许修改启动项，请稍后再试。' })
    } finally { setAutoLaunchBusy(false) }
  }

  const themeOptions: { value: ThemeMode; label: string }[] = [
    { value: 'light', label: '晨光' },
    { value: 'dark', label: '暮色' },
  ]

  return (
    <div className="page settings-page" data-testid="page-settings">
      <PageHeader
        eyebrow="设置"
        title={<>让这个家，<span className="greet-name">更合你的习惯</span></>}
        subtitle="从一束光到一次同步，把桌面上的米家调成你喜欢的样子。"
      />

      <div className="settings-grid">
        <div className="settings-column">
          <section className="panel settings-card rise" style={{ '--enter-delay': '70ms' } as CSSProperties} aria-labelledby="settings-look-title">
            <div className="settings-card__head">
              <span className="settings-card__icon"><HugeiconsIcon icon={Settings02Icon} size={19} /></span>
              <div><div className="eyebrow">外观与体验</div><h2 id="settings-look-title" className="settings-card__title display-serif">把光调成喜欢的色调</h2></div>
            </div>
            <SettingsRow title="界面主题" description="晨光清透温暖，暮色安静沉浸。">
              <GlassTabs key={theme} aria-label="界面主题" size="md" value={theme} onValueChange={(value) => { if (value === 'light' || value === 'dark') setTheme(value) }} options={themeOptions} />
            </SettingsRow>
            <SettingsRow title="环境光动效" description="背景里缓慢流动的晨昏光晕。关闭后完全静止。">
              <Switch label="" size="md" color="#e6a144" theme={theme} checked={ambientMotion} onChange={setAmbientMotion} />
            </SettingsRow>
            <SettingsRow title="自动同步频率" description={isReal ? '在后台安静地更新真实设备状态。' : '演示空间使用本地数据，不需要和云端同步。'}>
              <GlassSelect
                label=""
                className="w-44"
                value={String(refreshSeconds)}
                disabled={!isReal}
                onValueChange={(value) => { if (value) setRefreshSeconds(Number(value)) }}
                options={[
                  { value: '15', label: '每 15 秒' },
                  { value: '30', label: '每 30 秒' },
                  { value: '60', label: '每 1 分钟' },
                  { value: '120', label: '每 2 分钟' },
                ]}
              />
            </SettingsRow>
            <SettingsRow title="开机自动启动" description={desktop ? '登录 Windows 后，自动为你点亮这个窗口。' : '在桌面应用中可用；浏览器预览不支持。'}>
              <Switch label="" size="md" color="#e6a144" theme={theme} checked={autoLaunch} disabled={!desktop || autoLaunchBusy} onChange={(next) => { void toggleAutoLaunch(next) }} />
            </SettingsRow>
            <div className="settings-theme-preview" aria-hidden="true">
              <div className="settings-theme-preview__swatch settings-theme-preview__swatch--light"><i /><span /></div>
              <div className="settings-theme-preview__swatch settings-theme-preview__swatch--dark"><i /><span /></div>
              <p><Sun01IconWrap /> 晨光如纸，<Moon02IconWrap /> 暮色如墨。两种气质，同一个家。</p>
            </div>
          </section>

          <section className="panel settings-card rise" style={{ '--enter-delay': '120ms' } as CSSProperties} aria-labelledby="settings-about-title">
            <div className="settings-card__head">
              <span className="settings-card__icon settings-card__icon--sage"><HugeiconsIcon icon={Leaf01Icon} size={19} /></span>
              <div><div className="eyebrow">关于流光</div><h2 id="settings-about-title" className="settings-card__title display-serif">一扇更安静的米家窗口</h2></div>
            </div>
            <div className="about-brand">
              <BrandGlyph className="about-brand__glyph" />
              <div className="about-brand__copy">
                <strong>米家桌面 <span className="latin-italic">· 流光</span></strong>
                <span>版本 {appVersion} · 非官方桌面客户端</span>
              </div>
              <span className="chip chip--soft">v{appVersion}</span>
            </div>
            <div className="about-meta">
              <div><span>界面风格</span><b>Liquid Glass 流光玻璃</b></div>
              <div><span>运行平台</span><b>Windows 桌面版</b></div>
              <div><span>米家接口</span><b>米家接口组件 {status?.mijiaApiVersion ?? '5.0.0'}</b></div>
            </div>
            <div className="about-links">
              <a href="https://liquidglass.onemorethink.dev/docs" target="_blank" rel="noreferrer">流光玻璃组件文档 <HugeiconsIcon icon={ExternalLinkIcon} size={13} /></a>
              <a href="https://mijia-api.do1e.com/guide/introduction" target="_blank" rel="noreferrer">米家接口组件文档 <HugeiconsIcon icon={ExternalLinkIcon} size={13} /></a>
              <a href="https://github.com/lyhxx/mijia-glass-pc/blob/main/LICENSE" target="_blank" rel="noreferrer">GPL-3.0-or-later 许可 <HugeiconsIcon icon={ExternalLinkIcon} size={13} /></a>
              <a href="https://github.com/lyhxx/mijia-glass-pc" target="_blank" rel="noreferrer">源代码 <HugeiconsIcon icon={ExternalLinkIcon} size={13} /></a>
            </div>
            <p className="about-disclaimer">「米家桌面 · 流光」是独立开发的第三方客户端，与小米公司没有隶属关系。米家、米家 App 等名称与商标归其权利人所有。本项目整体以 GPL-3.0-or-later 许可证发布，完整许可与第三方声明随应用附带（资源目录 legal/）；你可以按该许可证使用、修改与再分发。</p>
          </section>
        </div>

        <div className="settings-column">
          <section className="panel settings-account rise" style={{ '--enter-delay': '95ms' } as CSSProperties} aria-labelledby="settings-account-title">
            <div className="settings-account__aura" aria-hidden="true" />
            <div className="settings-card__head">
              <span className="settings-card__icon settings-card__icon--amber"><HugeiconsIcon icon={Shield01Icon} size={19} /></span>
              <div><div className="eyebrow">账号与连接</div><h2 id="settings-account-title" className="settings-card__title display-serif">{isDemo ? '正在逛演示空间' : '已经和米家连在一起'}</h2></div>
            </div>
            <div className="settings-profile">
              <span className="settings-profile__avatar">{initialsOf(accountName)}</span>
              <div className="settings-profile__copy">
                <strong>{accountName}</strong>
                <span>{isDemo ? '演示访客 · 不读取任何真实账号数据' : isReal ? `米家账号 · 尾号 ${String(account?.userId ?? '----').slice(-4)}` : '尚未连接米家账号'}</span>
              </div>
              <span className={'chip ' + (isReal ? 'chip--green' : 'chip--amber')}>{isReal ? '真实连接' : '演示模式'}</span>
            </div>

            <div className="settings-account__facts">
              <div><HugeiconsIcon icon={CheckmarkCircle02Icon} size={16} /><span>{isDemo ? '演示模式不联网，所有操作只改变本机演示数据。' : '设备、场景与房间来自你的米家账号，实时同步。'}</span></div>
              <div><HugeiconsIcon icon={CheckmarkCircle02Icon} size={16} /><span>登录凭据由米家接口组件保存在本机数据目录，不经过第三方服务器。</span></div>
              <div><HugeiconsIcon icon={CheckmarkCircle02Icon} size={16} /><span>{isReal ? `共同步 ${snapshot?.devices.length ?? 0} 台设备，${snapshot?.scenes.length ?? 0} 个手动场景。` : '切换到真实账号后，可用同一套界面控制家中的米家设备。'}</span></div>
            </div>

            <div className="settings-account__actions">
              <GlassButton size="lg" material="tinted" className="bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={QrCodeIcon} />} onClick={openLogin}>
                {isDemo ? '连接真实米家' : '重新扫码登录'}
              </GlassButton>
              <GlassButton size="lg" icon={<HugeiconsIcon icon={RefreshCwIcon} />} disabled={refreshing} onClick={() => { void refresh(true, true) }}>
                {refreshing ? '正在同步…' : '立即同步'}
              </GlassButton>
            </div>
            <div className="settings-account__danger">
              {isDemo ? (
                <>
                  <div><strong>退出演示空间</strong><span>回到连接页，可以用米家 App 扫码登录真实账号。</span></div>
                  <GlassButton size="md" icon={<HugeiconsIcon icon={Logout05Icon} />} onClick={() => { void leaveDemo() }}>退出演示</GlassButton>
                </>
              ) : isReal ? (
                <>
                  <div><strong>退出米家账号</strong><span>会删除保存在这台电脑上的登录凭据，下次需要重新扫码。</span></div>
                  <GlassButton size="md" icon={<HugeiconsIcon icon={Logout05Icon} />} onClick={() => { void logout() }}>退出登录</GlassButton>
                </>
              ) : (
                <>
                  <div><strong>进入演示空间</strong><span>不需要米家账号，先体验完整的桌面控制。</span></div>
                  <GlassButton size="md" disabled={enteringDemo} onClick={() => { void enterDemo().catch(() => {}) }}>{enteringDemo ? '正在布置…' : '进入演示'}</GlassButton>
                </>
              )}
            </div>
          </section>

          <section className="panel settings-card settings-privacy rise" style={{ '--enter-delay': '145ms' } as CSSProperties} aria-labelledby="settings-privacy-title">
            <div className="settings-card__head">
              <span className="settings-card__icon settings-card__icon--sky"><HugeiconsIcon icon={Shield01Icon} size={19} /></span>
              <div><div className="eyebrow">数据与隐私</div><h2 id="settings-privacy-title" className="settings-card__title display-serif">你的家，只留在你的电脑上</h2></div>
            </div>
            <ul className="privacy-list">
              <li><span>01</span><div><strong>本地优先</strong><p>界面状态、收藏与偏好保存在本机；没有自建云端账号，也没有统计埋点。</p></div></li>
              <li><span>02</span><div><strong>只连接必要的服务</strong><p>登录与设备控制直接连接米家服务；设备能力由米家规格服务提供，并按型号缓存在本机。</p></div></li>
              <li><span>03</span><div><strong>随时可以离开</strong><p>退出登录会删除本机凭据；卸载应用后，本地数据目录可由你手动清除。</p></div></li>
            </ul>
            <div className="settings-privacy__foot">
              <button type="button" className="link-quiet" onClick={() => setPage('overview')}>返回家的概览 <HugeiconsIcon icon={ArrowUpRight01Icon} size={13} /></button>
              <span>米家桌面 · 流光 · 为 Windows 桌面而做</span>
            </div>
          </section>
        </div>
      </div>
    </div>
  )
}

function Sun01IconWrap() { return <span className="settings-theme-preview__sun"><HugeiconsIcon icon={Sun01Icon} size={12} /></span> }
function Moon02IconWrap() { return <span className="settings-theme-preview__moon"><HugeiconsIcon icon={Moon02Icon} size={12} /></span> }

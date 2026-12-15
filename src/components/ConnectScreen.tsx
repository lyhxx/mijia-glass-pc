import { useState } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { ArrowLeft01Icon, ArrowRight01Icon, LampIcon, QrCodeIcon, Shield01Icon, SparklesIcon } from '@hugeicons/core-free-icons'
import { GlassButton } from '@/components/liquid-glass'
import { BrandGlyph } from '@/components/BrandGlyph'
import { useApp } from '@/store/AppStore'
import { APP_VERSION } from '@/lib/version'
import { QrPanel } from './QrPanel'

const FEATURES = [
  { icon: QrCodeIcon, tone: 'amber', title: '用米家 App 扫码连接', desc: '不需要输入密码，登录凭据由 mijiaAPI 保存在本机。' },
  { icon: LampIcon, tone: 'jade', title: '一扇窗口，照看整个家', desc: '灯光、温度、帘影与场景，都收进桌面上的方寸之间。' },
  { icon: SparklesIcon, tone: 'sky', title: '会折射光的界面', desc: '每一枚按钮、每一张卡片，都来自 Liquid Glass UI。' },
]

export function ConnectScreen() {
  const { enterDemo, enteringDemo, completeLogin } = useApp()
  const [qrMode, setQrMode] = useState(false)

  return (
    <div className="connect-wrap" data-testid="connect-screen">
      <div className="connect-screen">
        <div className="connect-screen__inner">
          <section className="connect-hero rise" style={{ '--enter-delay': '40ms' } as React.CSSProperties}>
            <div className="connect-orbit" aria-hidden="true">
              <span className="connect-orbit__ring connect-orbit__ring--a" />
              <span className="connect-orbit__ring connect-orbit__ring--b" />
              <span className="connect-orbit__ring connect-orbit__ring--c" />
              <span className="connect-orbit__sun" />
            </div>
            <div className="connect-brand">
              <BrandGlyph className="connect-brand__glyph" />
              <div className="connect-brand__copy">
                <strong>米家桌面</strong>
                <span className="latin-italic">流光</span>
              </div>
              <span className="connect-brand__badge">WINDOWS</span>
            </div>

            <div className="connect-hero__copy">
              <div className="eyebrow">MIJIA · DESKTOP · IN FLOW</div>
              <h1 className="connect-title display-serif">让家，<br />在桌面<span className="connect-title__accent">流转</span>。</h1>
              <p className="connect-lead">扫码连接你的米家账号，在一扇更安静的窗口里，照看灯光、温度与每一个日常。光会折射，家会回应。</p>

              <div className="connect-features">
                {FEATURES.map((feature) => (
                  <div key={feature.title} className="connect-feature">
                    <span className={'connect-feature__icon connect-feature__icon--' + feature.tone}><HugeiconsIcon icon={feature.icon} size={19} strokeWidth={1.6} /></span>
                    <div><strong>{feature.title}</strong><span>{feature.desc}</span></div>
                  </div>
                ))}
              </div>

              <blockquote className="connect-quote">
                <span className="latin-italic">“</span>
                <p>灯亮起来的那一刻，家就开始说话了。</p>
              </blockquote>
            </div>
          </section>

          <section className={'connect-card rise' + (qrMode ? ' connect-card--qr' : '')} style={{ '--enter-delay': '140ms' } as React.CSSProperties} data-testid="connect-card">
            <div className="connect-card__glow" aria-hidden="true" />
            {!qrMode ? (
              <div className="connect-card__inner">
                <div className="connect-card__top"><span className="eyebrow">开始连接</span><span className="connect-card__step">01 <i /> 02</span></div>
                <h2 className="connect-card__title display-serif">回到你的<span className="latin-italic">家</span></h2>
                <p className="connect-card__desc">用米家 App 扫码登录真实账号，或者先走进一间已经为你布置好的演示公寓。</p>
                <div className="connect-card__actions">
                  <GlassButton size="lg" material="tinted" className="w-full bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={QrCodeIcon} />} iconPosition="start" onClick={() => setQrMode(true)} data-testid="start-qr-button">
                    用米家 App 扫码连接
                  </GlassButton>
                  <div className="connect-or"><i /><span>或者先逛逛</span><i /></div>
                  <GlassButton size="lg" material="tinted" className="w-full bg-white/60 text-[#29251c]" icon={<HugeiconsIcon icon={ArrowRight01Icon} />} disabled={enteringDemo} onClick={() => { void enterDemo().catch(() => {}) }} data-testid="enter-demo-button">
                    {enteringDemo ? '正在布置演示空间…' : '进入演示空间'}
                  </GlassButton>
                </div>
                <div className="connect-card__demo-note">
                  <span className="connect-demo-dot" /> 演示空间不需要账号，也不会连接米家或读取真实设备。
                </div>
                <div className="connect-card__trust">
                  <HugeiconsIcon icon={Shield01Icon} size={17} />
                  <p>登录凭据只保存在这台电脑上，由 mijiaAPI 维护，不会上传到其他服务器。</p>
                </div>
              </div>
            ) : (
              <div className="connect-card__inner connect-card__inner--qr">
                <div className="connect-card__top">
                  <span className="eyebrow">扫码连接</span>
                  <button type="button" className="link-quiet" onClick={() => setQrMode(false)}><HugeiconsIcon icon={ArrowLeft01Icon} size={13} /> 换一种方式</button>
                </div>
                <h2 className="connect-card__title display-serif">把米家，<span className="latin-italic">带到这里</span></h2>
                <QrPanel autoStart onAuthenticated={completeLogin} onBack={() => setQrMode(false)} />
                <div className="connect-card__trust connect-card__trust--qr">
                  <HugeiconsIcon icon={Shield01Icon} size={16} />
                  <p>二维码仅用于本次登录；过期后可以重新获取，不会影响你的米家账号安全。</p>
                </div>
              </div>
            )}
          </section>
        </div>
        <footer className="connect-footer">
          非小米官方产品 · 基于 <a href="https://liquidglass.onemorethink.dev/docs" target="_blank" rel="noreferrer">Liquid Glass</a> 与 <a href="https://mijia-api.do1e.com/guide/introduction" target="_blank" rel="noreferrer">mijiaAPI</a> · 米家桌面 · 流光 v{APP_VERSION}
        </footer>
      </div>
    </div>
  )
}

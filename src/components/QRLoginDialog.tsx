import { HugeiconsIcon } from '@hugeicons/react'
import { Cancel01Icon, QrCodeIcon } from '@hugeicons/core-free-icons'
import { GlassDialog, GlassDialogContent, GlassDialogDescription, GlassDialogTitle } from '@/components/liquid-glass/glass-dialog'
import { useApp } from '@/store/AppStore'
import { QrPanel } from './QrPanel'

export function QRLoginDialog() {
  const { loginOpen, closeLogin, completeLogin } = useApp()
  return (
    <GlassDialog open={loginOpen} onOpenChange={(open) => { if (!open) closeLogin() }}>
      <GlassDialogContent className="login-dialog w-[min(50rem,calc(100vw-3rem))]! max-w-none! gap-0! rounded-[34px]! p-0! overflow-hidden!" data-testid="login-dialog">
        <div className="login-dialog__inner">
          <div className="login-dialog__head">
            <span className="login-dialog__icon"><HugeiconsIcon icon={QrCodeIcon} size={22} /></span>
            <div className="login-dialog__copy">
              <GlassDialogTitle className="login-dialog__title display-serif">连接你的米家账号</GlassDialogTitle>
              <GlassDialogDescription className="login-dialog__desc">用米家 App 扫描二维码。登录成功后，当前窗口会自动切换到真实设备，无需重启。</GlassDialogDescription>
            </div>
            <button type="button" className="icon-button" aria-label="关闭登录窗口" onClick={closeLogin}><HugeiconsIcon icon={Cancel01Icon} size={18} /></button>
          </div>
          <QrPanel autoStart onAuthenticated={completeLogin} />
        </div>
      </GlassDialogContent>
    </GlassDialog>
  )
}

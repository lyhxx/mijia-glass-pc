import { useCallback, useEffect, useRef, useState } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { AlertCircleIcon, ArrowLeft01Icon, CheckmarkCircle02Icon, Refresh01Icon } from '@hugeicons/core-free-icons'
import { GlassButton } from '@/components/liquid-glass'
import { api, ApiError, errorMessage } from '@/lib/api'

type Phase = 'starting' | 'waiting' | 'success' | 'failed' | 'expired'

export function QrPanel({ autoStart = true, onAuthenticated, onBack }: { autoStart?: boolean; onAuthenticated: () => Promise<void> | void; onBack?: () => void }) {
  const [phase, setPhase] = useState<Phase>('starting')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [qrSvg, setQrSvg] = useState<string | null>(null)
  const [message, setMessage] = useState('')
  const [expiresAt, setExpiresAt] = useState<number>(0)
  const [now, setNow] = useState<number>(Date.now())
  const startedRef = useRef(false)
  const aliveRef = useRef(true)
  const onAuthRef = useRef(onAuthenticated)
  onAuthRef.current = onAuthenticated

  useEffect(() => {
    aliveRef.current = true
    return () => { aliveRef.current = false }
  }, [])

  const start = useCallback(async () => {
    setPhase('starting')
    setMessage('')
    setQrSvg(null)
    setSessionId(null)
    try {
      const session = await api.startQr()
      if (!aliveRef.current) return
      if (session.status === 'authenticated') {
        setPhase('success')
        setMessage('登录状态有效，正在同步…')
        await onAuthRef.current()
        return
      }
      if (session.status === 'failed' || session.status === 'expired' || !session.qrSvg) {
        setPhase(session.status === 'expired' ? 'expired' : 'failed')
        setMessage(session.message || '二维码没有成功生成，请再试一次。')
        return
      }
      setQrSvg(session.qrSvg)
      setSessionId(session.sessionId)
      setExpiresAt(Date.now() + Math.max(30, session.expiresInSeconds || 120) * 1000)
      setNow(Date.now())
      setPhase('waiting')
    } catch (error) {
      if (!aliveRef.current) return
      setPhase('failed')
      setMessage(errorMessage(error))
    }
  }, [])

  useEffect(() => {
    if (!autoStart || startedRef.current) return
    startedRef.current = true
    void start()
  }, [autoStart, start])

  useEffect(() => {
    if (phase !== 'waiting') return
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [phase])

  useEffect(() => {
    if (phase !== 'waiting' || !sessionId) return
    let stopped = false
    let timer: number | undefined
    const poll = async () => {
      try {
        const result = await api.pollQr(sessionId)
        if (stopped) return
        if (result.status === 'authenticated') {
          stopped = true
          setPhase('success')
          setMessage('已确认登录，正在同步你的家…')
          await onAuthRef.current()
          return
        }
        if (result.status === 'failed' || result.status === 'expired') {
          stopped = true
          setPhase(result.status)
          setMessage(result.message || (result.status === 'expired' ? '二维码已过期，请重新获取。' : '登录没有完成，请再试一次。'))
          return
        }
      } catch (error) {
        if (error instanceof ApiError && (error.status === 404 || error.code === 'QR_SESSION_NOT_FOUND')) {
          stopped = true
          setPhase('expired')
          setMessage('二维码已失效，请重新获取。')
          return
        }
      }
      if (!stopped) timer = window.setTimeout(() => { void poll() }, 1500)
    }
    timer = window.setTimeout(() => { void poll() }, 1200)
    return () => { stopped = true; if (timer) window.clearTimeout(timer) }
  }, [phase, sessionId])

  const remaining = Math.max(0, Math.ceil((expiresAt - now) / 1000))
  const countdown = `${String(Math.floor(remaining / 60)).padStart(2, '0')}:${String(remaining % 60).padStart(2, '0')}`
  const qrSrc = qrSvg ? 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(qrSvg) : null

  if (phase === 'success') {
    return (
      <div className="qr-result" role="status" data-testid="qr-success">
        <span className="qr-result__icon qr-result__icon--success"><HugeiconsIcon icon={CheckmarkCircle02Icon} size={34} /></span>
        <h3 className="display-serif">登录成功</h3>
        <p>{message || '正在同步你的家…'}</p>
        <span className="qr-result__spinner"><i className="spinner" /> 马上就好</span>
      </div>
    )
  }

  if (phase === 'failed' || phase === 'expired') {
    return (
      <div className="qr-result" role="alert" data-testid="qr-failed">
        <span className="qr-result__icon qr-result__icon--error"><HugeiconsIcon icon={AlertCircleIcon} size={32} /></span>
        <h3 className="display-serif">{phase === 'expired' ? '二维码过期了' : '没有连上米家'}</h3>
        <p>{message || '网络可能开了个小差，再获取一张二维码试试。'}</p>
        <div className="qr-result__actions">
          <GlassButton size="lg" material="tinted" className="bg-[#173a30] text-[#fff6e4]" icon={<HugeiconsIcon icon={Refresh01Icon} />} onClick={() => { void start() }}>重新获取二维码</GlassButton>
          {onBack ? <GlassButton size="lg" onClick={onBack}>返回</GlassButton> : null}
        </div>
      </div>
    )
  }

  return (
    <div className="qr-panel" data-testid="qr-panel">
      <div className={'qr-frame' + (phase === 'starting' ? ' is-loading' : '')}>
        {qrSrc && phase === 'waiting' ? (
          <img src={qrSrc} alt="米家 App 登录二维码" draggable={false} data-testid="qr-image" />
        ) : (
          <div className="qr-frame__loading"><i className="spinner" /><span>正在向米家请求二维码…</span></div>
        )}
        <span className="qr-corner qr-corner--tl" /><span className="qr-corner qr-corner--tr" />
        <span className="qr-corner qr-corner--bl" /><span className="qr-corner qr-corner--br" />
      </div>
      <div className="qr-panel__copy">
        <div className="qr-panel__status"><i className="qr-pulse" /> 等待米家 App 扫码</div>
        <h3 className="display-serif">用米家 App 扫一扫</h3>
        <p>打开手机上的米家 App，点右上角的扫一扫，对准左边的二维码并确认登录。</p>
        <ol className="qr-steps">
          <li><span>1</span>打开米家 App，点击右上角「扫一扫」</li>
          <li><span>2</span>扫描二维码，在手机上确认登录</li>
          <li><span>3</span>这个窗口会自动同步你的家</li>
        </ol>
        <div className="qr-panel__foot">
          <span className="qr-timer">二维码 <b>{countdown}</b> 后过期</span>
          {onBack ? <button type="button" className="link-quiet" onClick={onBack}><HugeiconsIcon icon={ArrowLeft01Icon} size={13} /> 换一种方式</button> : null}
        </div>
      </div>
    </div>
  )
}

import { useEffect, useRef, useState } from 'react'
import { HugeiconsIcon } from '@hugeicons/react'
import { AlertCircleIcon, InformationCircleIcon } from '@hugeicons/core-free-icons'
import { RangeSlider } from '@/components/liquid-glass/controls/RangeSlider'
import { Switch } from '@/components/liquid-glass/controls/Switch'
import { GlassTabs } from '@/components/liquid-glass'
import { GlassSelect } from '@/components/liquid-glass/glass-select'
import { CAPABILITY_LABEL, CATEGORY_META, getCapability } from '@/lib/deviceMeta'
import { useApp } from '@/store/AppStore'
import type { Capability, CapabilityKey, Device } from '@/types'

const CONTROL_ORDER: CapabilityKey[] = ['power', 'brightness', 'colorTemp', 'targetTemp', 'position', 'humidity', 'mode', 'fanSpeed', 'speed', 'volume']
const RANGE_SUFFIX: Partial<Record<CapabilityKey, string>> = { brightness: '%', colorTemp: 'K', targetTemp: '°C', position: '%', humidity: '%', volume: '%' }

const CONTROL_HINTS: Partial<Record<CapabilityKey, string>> = {
  power: '打开或关闭这台设备',
  brightness: '从柔和微光到饱满明亮',
  colorTemp: '从温暖烛光到清透日光',
  targetTemp: '希望房间达到的舒适温度',
  position: '0% 完全合上，100% 完全打开',
  humidity: '理想湿度通常在 45% 到 60% 之间',
  mode: '选择此刻适合的运行方式',
  fanSpeed: '选择送风的强度',
  speed: '调整设备运转的速度',
  volume: '调整音箱输出的音量',
}

function rangeLabel(cap: Capability): string {
  const suffix = cap.range?.unit || RANGE_SUFFIX[cap.key]
  return suffix ? `${cap.label}（${suffix}）` : cap.label
}

function sliderIcons(cap: Capability): { start?: 'moon' | 'sun' | 'minus' | 'plus' | 'volume'; end?: 'moon' | 'sun' | 'minus' | 'plus' | 'volume' } {
  if (cap.key === 'brightness' || cap.key === 'colorTemp') return { start: 'moon', end: 'sun' }
  if (cap.key === 'volume') return { start: 'volume', end: 'plus' }
  if (cap.key === 'position') return { start: 'minus', end: 'plus' }
  return { start: 'minus', end: 'plus' }
}

export function DeviceControls({ device }: { device: Device }) {
  const { theme } = useApp()
  const meta = CATEGORY_META[device.category] ?? CATEGORY_META.other
  const capabilities = [...device.capabilities]
    .filter((capability) => capability.writable)
    .sort((a, b) => CONTROL_ORDER.indexOf(a.key) - CONTROL_ORDER.indexOf(b.key))

  if (!device.online) {
    return (
      <div className="control-notice">
        <HugeiconsIcon icon={AlertCircleIcon} size={20} />
        <div><strong>设备暂时离线</strong><p>米家没有收到它的回应。请检查电源或网络，稍后会自动同步。</p></div>
      </div>
    )
  }
  if (capabilities.length === 0) {
    return (
      <div className="control-notice">
        <HugeiconsIcon icon={InformationCircleIcon} size={20} />
        <div><strong>只读设备</strong><p>这台设备目前只提供状态读数，没有可以调节的选项。{device.category === 'sensor' ? '传感器会持续更新温度与湿度。' : ''}</p></div>
      </div>
    )
  }

  return (
    <div className="controls-stack">
      {capabilities.map((capability) => {
        if (capability.type === 'boolean') {
          const checked = device.state[capability.key] === true
          return <PowerControl key={capability.key} device={device} capability={capability} checked={checked} accent={meta.accent} theme={theme} />
        }
        if (capability.type === 'range' && capability.range) {
          return <SliderControl key={capability.key} device={device} capability={capability} accent={meta.accent} theme={theme} />
        }
        if (capability.type === 'enum' && capability.options?.length) {
          return <EnumControl key={capability.key} device={device} capability={capability} />
        }
        return null
      })}
    </div>
  )
}

function PowerControl({ device, capability, checked, accent, theme }: { device: Device; capability: Capability; checked: boolean; accent: string; theme: 'light' | 'dark' }) {
  const { controlDevice, isDevicePending } = useApp()
  const pending = isDevicePending(device.id, capability.key)
  return (
    <div className="control-row">
      <div className="control-row__copy">
        <span>{capability.label || CAPABILITY_LABEL.power}</span>
        <small>{CONTROL_HINTS.power}</small>
      </div>
      <Switch label="" size="md" color={accent} theme={theme} checked={checked} disabled={pending} onChange={(next) => { void controlDevice(device.id, 'power', next).catch(() => {}) }} />
    </div>
  )
}

function SliderControl({ device, capability, accent, theme }: { device: Device; capability: Capability; accent: string; theme: 'light' | 'dark' }) {
  const { controlDevice } = useApp()
  const range = capability.range!
  const remoteValue = typeof device.state[capability.key] === 'number' ? Math.round(Number(device.state[capability.key])) : range.min
  const [localValue, setLocalValue] = useState(remoteValue)
  const localRef = useRef(remoteValue)
  const sentRef = useRef(remoteValue)
  const timerRef = useRef<number | null>(null)
  const interactingRef = useRef(false)

  useEffect(() => {
    if (interactingRef.current) return
    localRef.current = remoteValue
    sentRef.current = remoteValue
    setLocalValue(remoteValue)
  }, [remoteValue])

  useEffect(() => () => { if (timerRef.current) window.clearTimeout(timerRef.current) }, [])

  const commit = () => {
    if (timerRef.current) { window.clearTimeout(timerRef.current); timerRef.current = null }
    const value = localRef.current
    sentRef.current = value
    void controlDevice(device.id, capability.key, value).then((result) => {
      if (result && typeof result.device.state[capability.key] === 'number' && !interactingRef.current) {
        const actual = Math.round(Number(result.device.state[capability.key]))
        if (sentRef.current === value) { localRef.current = actual; sentRef.current = actual; setLocalValue(actual) }
      }
    }).catch(() => {
      const fallback = typeof device.state[capability.key] === 'number' ? Math.round(Number(device.state[capability.key])) : range.min
      localRef.current = fallback; sentRef.current = fallback; setLocalValue(fallback)
    })
  }

  const handleChange = (next: number) => {
    interactingRef.current = true
    localRef.current = next
    setLocalValue(next)
    if (timerRef.current) window.clearTimeout(timerRef.current)
    timerRef.current = window.setTimeout(() => { commit() }, 280)
  }
  const flush = () => { interactingRef.current = false; commit() }
  const icons = sliderIcons(capability)

  return (
    <div className="control-slider" onPointerUpCapture={flush} onPointerCancelCapture={flush} onKeyUpCapture={flush} onBlurCapture={flush}>
      <RangeSlider
        label={rangeLabel(capability)}
        value={localValue}
        onChange={handleChange}
        min={range.min}
        max={range.max}
        step={range.step || 1}
        color={accent}
        theme={theme}
        startIcon={icons.start ?? 'none'}
        endIcon={icons.end ?? 'none'}
        showValue
      />
      <p className="control-slider__hint">{CONTROL_HINTS[capability.key]}</p>
    </div>
  )
}

function EnumControl({ device, capability }: { device: Device; capability: Capability }) {
  const { controlDevice, isDevicePending, theme } = useApp()
  const options = capability.options ?? []
  const current = String(device.state[capability.key] ?? options[0]?.value ?? '')
  const pending = isDevicePending(device.id, capability.key)
  const label = capability.label || CAPABILITY_LABEL[capability.key]
  const choose = (value: string | null) => {
    if (value === null || value === current) return
    void controlDevice(device.id, capability.key, value).catch(() => {})
  }

  if (options.length <= 4) {
    return (
      <div className="control-enum">
        <div className="control-enum__head">
          <span className="control-label">{label}</span>
          <small>{pending ? '正在同步…' : CONTROL_HINTS[capability.key]}</small>
        </div>
        <div className={pending ? 'opacity-70 pointer-events-none' : ''}>
          <GlassTabs aria-label={label} size="md" value={current} onValueChange={choose} options={options.map((option) => ({ value: option.value, label: option.label }))} />
        </div>
      </div>
    )
  }
  return (
    <div className="control-enum">
      <GlassSelect label={label} options={options} value={current} onValueChange={choose} className="w-full" placeholder="请选择" />
      <p className="control-slider__hint">{CONTROL_HINTS[capability.key]}</p>
    </div>
  )
}

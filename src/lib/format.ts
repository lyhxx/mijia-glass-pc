export function greetingFor(date: Date): string {
  const hour = date.getHours()
  if (hour < 5) return '夜深了'
  if (hour < 9) return '早上好'
  if (hour < 12) return '上午好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  if (hour < 23) return '晚上好'
  return '夜深了'
}

export function dateEyebrow(date: Date): string {
  const week = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'][date.getDay()]
  return `${date.getMonth() + 1}月${date.getDate()}日 · ${week}`
}

export function timeGreeting(date: Date): string {
  const hour = date.getHours()
  if (hour < 5) return '夜色正好'
  if (hour < 11) return '晨光正好'
  if (hour < 17) return '午后的光'
  if (hour < 21) return '暮色渐浓'
  return '夜晚安静'
}

export function formatGeneratedAt(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '刚刚'
  return `${pad2(date.getHours())}:${pad2(date.getMinutes())} 更新`
}

export function pad2(value: number): string {
  return String(value).padStart(2, '0')
}

export function formatKwh(value: number): string {
  return value.toFixed(1)
}

export function initialsOf(name: string): string {
  const trimmed = name.trim()
  if (!trimmed) return '米'
  if (/^[a-zA-Z]/.test(trimmed)) return trimmed.slice(0, 2).toUpperCase()
  return trimmed.slice(-2)
}

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value))
}

export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

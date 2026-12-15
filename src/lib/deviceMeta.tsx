import type { IconSvgElement } from '@hugeicons/react'
import {
  AirVentIcon, BatteryFullIcon, BedSingleIcon, BlindsIcon, Camera01Icon, Coffee01Icon, CurtainsIcon,
  Door01Icon, DropletIcon, Fan01Icon, Film01Icon, FireIcon, FlowerPotIcon, FocusIcon, Home01Icon,
  LampFloorIcon, LightbulbIcon, Moon02Icon, Plug02Icon, PowerSocket01Icon, Router01Icon, RunningShoesIcon,
  SnowIcon, SofaSingleIcon, Speaker01Icon, SunriseIcon, SunsetIcon, ThermometerIcon, Tree01Icon,
  VacuumCleanerIcon, WashingMachineIcon, WindPowerIcon,
} from '@hugeicons/core-free-icons'
import type { Capability, CapabilityKey, Device, DeviceCategory, EnergyBreakdown, Scene } from '@/types'

export interface CategoryMeta {
  label: string
  icon: IconSvgElement
  accent: string
  soft: string
  deep: string
  tint: string
}

export const CATEGORY_META: Record<DeviceCategory, CategoryMeta> = {
  light: { label: '灯光', icon: LightbulbIcon, accent: '#e99b3f', soft: '#ffe0aa', deep: '#6f410b', tint: 'linear-gradient(140deg, #fff2d1 0%, #ffcf82 45%, #ef9447 100%)' },
  'air-conditioner': { label: '空调', icon: SnowIcon, accent: '#5598b5', soft: '#c8e7f2', deep: '#153f51', tint: 'linear-gradient(140deg, #e4f5fa 0%, #a8d9ea 48%, #5fa3c0 100%)' },
  curtain: { label: '窗帘', icon: CurtainsIcon, accent: '#c98972', soft: '#f2d1c4', deep: '#5e3023', tint: 'linear-gradient(140deg, #fff0e8 0%, #f0c8b6 50%, #cf8d77 100%)' },
  purifier: { label: '净化器', icon: AirVentIcon, accent: '#3f9883', soft: '#c7e8dc', deep: '#143f35', tint: 'linear-gradient(140deg, #e7f7f0 0%, #b2e0ce 48%, #67b39d 100%)' },
  humidifier: { label: '加湿器', icon: DropletIcon, accent: '#5f9fb6', soft: '#cde6ef', deep: '#193e4b', tint: 'linear-gradient(140deg, #e9f8fc 0%, #bde1ed 50%, #7ab1c4 100%)' },
  fan: { label: '风扇', icon: Fan01Icon, accent: '#7795a8', soft: '#d8e5e9', deep: '#27424f', tint: 'linear-gradient(140deg, #f2f6f5 0%, #cfdfe3 50%, #94afba 100%)' },
  switch: { label: '开关', icon: PowerSocket01Icon, accent: '#bf8b43', soft: '#f2dfc0', deep: '#5e4017', tint: 'linear-gradient(140deg, #fff4de 0%, #eccf9f 48%, #d29a53 100%)' },
  outlet: { label: '插座', icon: Plug02Icon, accent: '#b98548', soft: '#f1dfc5', deep: '#583a16', tint: 'linear-gradient(140deg, #fff5e4 0%, #ecd4af 50%, #c99b62 100%)' },
  sensor: { label: '传感器', icon: ThermometerIcon, accent: '#7f9e7f', soft: '#d8e6d2', deep: '#2a442b', tint: 'linear-gradient(140deg, #f1f7eb 0%, #d4e4c8 50%, #9fbc91 100%)' },
  vacuum: { label: '清洁', icon: VacuumCleanerIcon, accent: '#87928c', soft: '#dde2dd', deep: '#303b36', tint: 'linear-gradient(140deg, #f5f5ef 0%, #dadfd8 50%, #a4afa7 100%)' },
  speaker: { label: '音箱', icon: Speaker01Icon, accent: '#997fb0', soft: '#e5d9ef', deep: '#422f52', tint: 'linear-gradient(140deg, #f6effb 0%, #d9c5e7 50%, #a789bb 100%)' },
  heater: { label: '取暖', icon: FireIcon, accent: '#d97551', soft: '#f4d2c3', deep: '#652b18', tint: 'linear-gradient(140deg, #fff0e8 0%, #f5c2ab 50%, #dd7e5a 100%)' },
  'pet-feeder': { label: '宠物', icon: FlowerPotIcon, accent: '#c79660', soft: '#f1e0c8', deep: '#60401e', tint: 'linear-gradient(140deg, #fff6e8 0%, #ecd3b3 50%, #d1a06c 100%)' },
  gateway: { label: '网关', icon: Router01Icon, accent: '#6d9686', soft: '#d4e5dc', deep: '#274638', tint: 'linear-gradient(140deg, #f0f8f4 0%, #cee1d7 50%, #8fb4a3 100%)' },
  lock: { label: '门锁', icon: Door01Icon, accent: '#8b857a', soft: '#e4ddd0', deep: '#39342b', tint: 'linear-gradient(140deg, #f8f3e8 0%, #ded5c5 50%, #aea390 100%)' },
  camera: { label: '摄像头', icon: Camera01Icon, accent: '#7b8fa1', soft: '#d5e0e8', deep: '#2c3e4e', tint: 'linear-gradient(140deg, #f1f6f9 0%, #cedce5 50%, #93a8b8 100%)' },
  other: { label: '其他设备', icon: WashingMachineIcon, accent: '#8f9a90', soft: '#e0e5dd', deep: '#343d35', tint: 'linear-gradient(140deg, #f7f6ef 0%, #dee2d9 50%, #acb5a9 100%)' },
}

export const CAPABILITY_LABEL: Record<CapabilityKey, string> = {
  power: '电源', brightness: '亮度', colorTemp: '色温', targetTemp: '目标温度', mode: '运行模式',
  fanSpeed: '风速', position: '开合程度', humidity: '目标湿度', volume: '音量', speed: '速度',
}

export function getCapability(device: Device, key: CapabilityKey): Capability | undefined {
  return device.capabilities.find((item) => item.key === key)
}

export function stateNumber(device: Device, key: string): number | null {
  const value = device.state[key]
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

export function hasReading(device: Device, key: string): boolean {
  return typeof device.state[key] === 'number'
}

export function capabilityOptionLabel(capability: Capability, value: unknown): string {
  if (!capability.options) return String(value ?? '')
  return capability.options.find((option) => option.value === String(value))?.label ?? String(value ?? '')
}

export function primaryStatus(device: Device): { value: string; unit: string; caption: string } {
  const s = device.state
  if (!device.online) return { value: '离线', unit: '', caption: '暂时无法连接' }
  const power = s.power
  switch (device.category) {
    case 'light': {
      if (power === false) {
        const b = stateNumber(device, 'brightness')
        return { value: '关', unit: '', caption: b === null ? '灯光已关闭' : `亮度设定 ${Math.round(b)}%` }
      }
      const b = stateNumber(device, 'brightness')
      return { value: b === null ? '亮' : String(Math.round(b)), unit: b === null ? '' : '%', caption: '亮度' }
    }
    case 'air-conditioner': {
      if (power === false) {
        const t = stateNumber(device, 'targetTemp')
        return { value: '关', unit: '', caption: t === null ? '空调已关闭' : `设定 ${t}°C` }
      }
      const t = stateNumber(device, 'targetTemp')
      return { value: t === null ? '开' : String(t), unit: t === null ? '' : '°', caption: '目标温度' }
    }
    case 'curtain': {
      const p = stateNumber(device, 'position')
      return { value: p === null ? '—' : String(Math.round(p)), unit: '%', caption: p !== null && p > 5 ? '帘布已拉开' : '帘布已合上' }
    }
    case 'purifier': {
      if (power === false) return { value: '关', unit: '', caption: '净化器已关闭' }
      const p = stateNumber(device, 'pm25')
      return p === null ? { value: '净', unit: '', caption: '空气净化中' } : { value: String(Math.round(p)), unit: '', caption: 'PM2.5 · μg/m³' }
    }
    case 'humidifier': {
      if (power === false) {
        const h = stateNumber(device, 'humidity')
        return { value: '关', unit: '', caption: h === null ? '加湿器已关闭' : `目标湿度 ${Math.round(h)}%` }
      }
      const h = stateNumber(device, 'humidity')
      return h === null ? { value: '开', unit: '', caption: '加湿中' } : { value: String(Math.round(h)), unit: '%', caption: '目标湿度' }
    }
    case 'speaker': {
      if (power === false) {
        const v = stateNumber(device, 'volume')
        return { value: '关', unit: '', caption: v === null ? '音箱已关闭' : `音量设定 ${Math.round(v)}%` }
      }
      const v = stateNumber(device, 'volume')
      return { value: v === null ? '—' : String(Math.round(v)), unit: '%', caption: '当前音量' }
    }
    case 'sensor': {
      const t = stateNumber(device, 'temperature')
      const h = stateNumber(device, 'humidity')
      if (t !== null) return { value: t.toFixed(1), unit: '°C', caption: h === null ? '室内温度' : `湿度 ${Math.round(h)}%` }
      return h === null ? { value: '在线', unit: '', caption: '正在感知' } : { value: String(Math.round(h)), unit: '%', caption: '相对湿度' }
    }
    case 'vacuum': {
      const b = stateNumber(device, 'battery')
      return { value: b === null ? '在线' : String(Math.round(b)), unit: b === null ? '' : '%', caption: '剩余电量' }
    }
    case 'camera': return { value: '守护', unit: '', caption: '正在看家' }
    case 'switch':
    case 'outlet': {
      const w = stateNumber(device, 'powerW')
      const kwh = stateNumber(device, 'energyKwh')
      const livePower = typeof power === 'boolean' && !power ? 0 : w
      if (kwh !== null) {
        const caption = power === false || livePower === null ? '累计用电' : `累计用电 · 当前 ${Math.round(livePower)} W`
        return { value: kwh.toFixed(1), unit: 'kWh', caption }
      }
      if (power === false) return { value: '关', unit: '', caption: device.category === 'outlet' ? '插座已断电' : '开关已关闭' }
      if (w !== null) return { value: String(Math.round(w)), unit: 'W', caption: '实时功率' }
      return { value: '开', unit: '', caption: device.category === 'outlet' ? '正在供电' : '开关已开启' }
    }
    default: {
      if (power === false) return { value: '关', unit: '', caption: '设备已关闭' }
      if (power === true) return { value: '开', unit: '', caption: '设备运行正常' }
      return device.online
        ? { value: '正常', unit: '', caption: '设备运行正常' }
        : { value: '离线', unit: '', caption: '同步后会自动恢复' }
    }
  }
}

export interface SceneMeta { label: string; icon: IconSvgElement; gradient: string; ink: string; soft: string; description: string }

export const SCENE_META: Record<string, SceneMeta> = {
  morning: { label: '晨起', icon: SunriseIcon, gradient: 'linear-gradient(145deg, #ffdca6 0%, #f3a572 42%, #98c4b7 100%)', ink: '#452a14', soft: 'rgba(255,244,222,.76)', description: '让光慢慢醒来' },
  home: { label: '归家', icon: Home01Icon, gradient: 'linear-gradient(145deg, #ffe9be 0%, #f4a561 42%, #d97658 100%)', ink: '#482312', soft: 'rgba(255,238,212,.8)', description: '推门，就是刚刚好的温度' },
  movie: { label: '观影', icon: Film01Icon, gradient: 'linear-gradient(145deg, #2d2a4f 0%, #534275 48%, #b66b72 100%)', ink: '#fff3e4', soft: 'rgba(255,235,222,.2)', description: '调暗灯光，把夜晚留给故事' },
  focus: { label: '专注', icon: FocusIcon, gradient: 'linear-gradient(145deg, #d7efe3 0%, #7eb9a4 48%, #316c61 100%)', ink: '#102f28', soft: 'rgba(239,252,244,.74)', description: '一束安静的光，陪你进入心流' },
  sleep: { label: '入睡', icon: Moon02Icon, gradient: 'linear-gradient(145deg, #1d2b46 0%, #393e67 50%, #8c75a2 100%)', ink: '#f8efe4', soft: 'rgba(241,231,255,.2)', description: '把今天轻轻合上' },
  away: { label: '离家', icon: Door01Icon, gradient: 'linear-gradient(145deg, #e8d4b5 0%, #b88d70 48%, #5e5854 100%)', ink: '#2d2218', soft: 'rgba(255,248,232,.7)', description: '关好灯，安心出门' },
  garden: { label: '庭院', icon: Tree01Icon, gradient: 'linear-gradient(145deg, #d6e8bb 0%, #8eb78c 48%, #3f7567 100%)', ink: '#1a392b', soft: 'rgba(244,251,230,.74)', description: '晚风穿过枝叶，灯刚刚好' },
  automation: { label: '自动化', icon: WindPowerIcon, gradient: 'linear-gradient(145deg, #efe5d1 0%, #d8b795 48%, #8ca9a2 100%)', ink: '#322a20', soft: 'rgba(255,250,238,.76)', description: '按你的方式，自动发生' },
}

export function sceneMeta(scene: Scene): SceneMeta {
  return SCENE_META[scene.kind] ?? SCENE_META.automation
}

export function sceneSubtitle(scene: Scene, devices: Device[]): string {
  const meta = sceneMeta(scene)
  return scene.kind === 'automation' && devices.length > 0 ? '手动场景 · 米家同步' : meta.description
}

export const ENERGY_COLORS: Record<string, string> = {
  'air-conditioner': '#5b9fba', light: '#e9a94d', purifier: '#51a18d', humidifier: '#7db6c8', vacuum: '#94a39b',
  heater: '#d97d59', speaker: '#9b83b3', switch: '#c69a62', outlet: '#c69a62', other: '#9aa59c',
}

export function energyColor(item: EnergyBreakdown): string {
  return ENERGY_COLORS[item.category] ?? '#9aa59c'
}

export const ROOM_ICONS = [SofaSingleIcon, BedSingleIcon, Coffee01Icon, LampFloorIcon, BlindsIcon, FlowerPotIcon, RunningShoesIcon]

export function roomIcon(name: string): IconSvgElement {
  if (/客厅|起居/.test(name)) return SofaSingleIcon
  if (/卧|床/.test(name)) return BedSingleIcon
  if (/书|工作/.test(name)) return Coffee01Icon
  if (/厨|餐/.test(name)) return Coffee01Icon
  if (/阳台|院|花园|庭/.test(name)) return BlindsIcon
  if (/玄关|走廊|门/.test(name)) return Door01Icon
  if (/卫|浴/.test(name)) return DropletIcon
  return Home01Icon
}

import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const serverDir = path.join(root, 'server')
const venvPython = path.join(serverDir, '.venv', 'Scripts', 'python.exe')

function probe(command, args = []) {
  const result = spawnSync(command, [...args, '-c', 'import sys; print("%d.%d" % sys.version_info[:2])'], { cwd: root, encoding: 'utf8', windowsHide: true })
  if (result.status !== 0) return null
  const match = String(result.stdout || '').trim().match(/^(\d+)\.(\d+)$/)
  if (!match) return null
  return { command, args, major: Number(match[1]), minor: Number(match[2]), label: `${command} ${args.join(' ')}`.trim() + ` (Python ${match[1]}.${match[2]})` }
}

function findPython() {
  const candidates = []
  if (process.env.PYTHON) candidates.push({ command: process.env.PYTHON, args: [] })
  candidates.push({ command: 'py', args: ['-3.12'] }, { command: 'python3.12', args: [] }, { command: 'python3', args: [] }, { command: 'python', args: [] })
  // Also consider interpreters registered with the Windows Python launcher, including uv-managed ones.
  const launcher = spawnSync('py', ['-0p'], { cwd: root, encoding: 'utf8', windowsHide: true })
  if (launcher.status === 0) {
    for (const line of String(launcher.stdout || '').split(/\r?\n/)) {
      const match = line.match(/([A-Za-z]:\\.*?python(?:\.exe)?)\s*$/)
      if (match && !candidates.some((item) => item.command.toLowerCase() === match[1].toLowerCase())) candidates.push({ command: match[1], args: [] })
    }
  }
  const found = []
  for (const candidate of candidates) {
    const info = probe(candidate.command, candidate.args)
    if (info && info.major === 3 && info.minor >= 10 && info.minor <= 13) found.push(info)
  }
  found.sort((a, b) => b.minor - a.minor)
  return found[0] || null
}

if (!fs.existsSync(venvPython)) {
  const python = findPython()
  if (!python) {
    console.error('没有找到 Python 3.10–3.13。请安装 Python 3.12，或设置 PYTHON 环境变量指向 3.12 的 python.exe，然后重新运行 npm run setup:server。')
    process.exit(1)
  }
  console.log('使用 ' + python.label + ' 创建 server/.venv …')
  const created = spawnSync(python.command, [...python.args, '-m', 'venv', path.join(serverDir, '.venv')], { cwd: root, stdio: 'inherit', windowsHide: true })
  if (created.status !== 0) process.exit(created.status ?? 1)
} else {
  console.log('已存在 server/.venv，更新 Python 依赖 …')
}

const installed = spawnSync(venvPython, ['-m', 'pip', 'install', '-r', path.join(serverDir, 'requirements-dev.txt')], { cwd: root, stdio: 'inherit', windowsHide: true, env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' } })
if (installed.status !== 0) process.exit(installed.status ?? 1)
console.log('后端环境已就绪：' + venvPython)

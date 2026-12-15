import { spawnSync } from 'node:child_process'
import path from 'node:path'
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const serverDir = path.join(root, 'server')
const python = path.join(serverDir, '.venv', 'Scripts', 'python.exe')
const distDir = path.join(serverDir, 'dist')
const buildDir = path.join(serverDir, 'build')
const specDir = path.join(root, '.spec-build')
if (!fs.existsSync(python)) { console.error('缺少 server/.venv，请先创建 Python 3.12 虚拟环境并安装 server/requirements.txt'); process.exit(1) }
if (!fs.existsSync(path.join(serverDir, 'run.py'))) { console.error('缺少 server/run.py'); process.exit(1) }
fs.mkdirSync(specDir, { recursive: true })

function run(args, label) {
  console.log('\n> ' + label)
  const result = spawnSync(python, args, { cwd: root, stdio: 'inherit', env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' } })
  if (result.error) throw result.error
  if (result.status !== 0) process.exit(result.status ?? 1)
}

const hasPyInstaller = spawnSync(python, ['-c', 'import PyInstaller'], { cwd: root, stdio: 'ignore' }).status === 0
if (!hasPyInstaller) run(['-m', 'pip', 'install', 'pyinstaller'], '安装 PyInstaller')

const args = [
  '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile',
  '--name', 'mijia-server',
  '--distpath', distDir, '--workpath', buildDir, '--specpath', specDir,
  '--paths', serverDir,
  '--collect-all', 'mijiaAPI',
  '--collect-submodules', 'qrcode',
  '--collect-submodules', 'uvicorn',
  '--collect-submodules', 'fastapi',
  '--collect-submodules', 'starlette',
  '--collect-submodules', 'anyio',
  '--collect-submodules', 'pydantic',
  '--collect-submodules', 'pydantic_core',
  '--hidden-import', 'uvicorn.logging',
  '--hidden-import', 'uvicorn.loops.auto',
  '--hidden-import', 'uvicorn.protocols.http.auto',
  '--hidden-import', 'uvicorn.protocols.websockets.auto',
  '--hidden-import', 'uvicorn.lifespan.on',
  '--hidden-import', 'qrcode.image.svg',
  path.join(serverDir, 'run.py'),
]
run(args, 'PyInstaller 打包 mijia-server.exe')
const exe = path.join(distDir, 'mijia-server.exe')
if (!fs.existsSync(exe)) { console.error('打包结束但未找到 ' + exe); process.exit(1) }
const stat = fs.statSync(exe)
console.log(`\n✓ 后端已打包: ${exe} (${(stat.size / 1024 / 1024).toFixed(1)} MB)`)

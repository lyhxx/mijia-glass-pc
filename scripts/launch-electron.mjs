import { spawn } from 'node:child_process'
import path from 'node:path'
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const isDev = process.argv.includes('--dev')
const electronPackage = JSON.parse(fs.readFileSync(path.join(root, 'node_modules', 'electron', 'package.json'), 'utf8'))
let electronBinary = path.join(root, 'node_modules', 'electron', 'dist', process.platform === 'win32' ? 'electron.exe' : process.platform === 'darwin' ? 'Electron.app/Contents/MacOS/Electron' : 'electron')
if (!fs.existsSync(electronBinary)) { console.error('Electron 尚未安装完整，请先运行 npm install 并确保 Electron 二进制存在'); process.exit(1) }
const env = { ...process.env }
delete env.ELECTRON_RUN_AS_NODE
if (isDev) { env.VITE_DEV_SERVER_URL = env.VITE_DEV_SERVER_URL || 'http://127.0.0.1:5173'; env.ELECTRON_DISABLE_SECURITY_WARNINGS = 'true' }
const extraArgs = process.argv.slice(2).filter((item) => item !== '--dev')
const child = spawn(electronBinary, [root, ...extraArgs], { cwd: root, stdio: 'inherit', env })
child.on('exit', (code, signal) => { if (signal) process.kill(process.pid, signal); else process.exit(code ?? 0) })
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => { if (!child.killed) child.kill(signal) })

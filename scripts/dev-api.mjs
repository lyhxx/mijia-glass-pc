import { spawn } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import fs from 'node:fs'
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const py = path.join(root, 'server', '.venv', 'Scripts', 'python.exe')
if (!fs.existsSync(py)) { console.error('缺少 server/.venv，请先按 README 安装 Python 依赖'); process.exit(1) }
const child = spawn(py, [path.join(root,'server','run.py'), '--port', '8765', '--data-dir', path.join(root,'.data','dev')], { cwd: root, stdio: 'inherit', env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' } })
child.on('exit', (code) => process.exit(code ?? 0))
for (const sig of ['SIGINT','SIGTERM']) process.on(sig, () => child.kill(sig))

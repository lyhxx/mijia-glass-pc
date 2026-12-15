import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'))
const releaseDir = path.join(root, 'release')
const unpacked = path.join(releaseDir, 'win-unpacked')
const output = path.join(releaseDir, `MiHomeGlass-${pkg.version}-Green.zip`)

if (!fs.existsSync(unpacked)) {
  console.error('没有找到 release\\win-unpacked，请先完成安装版构建。')
  process.exit(1)
}
if (fs.existsSync(output)) fs.rmSync(output, { force: true })

// 绿色解压版：把 Electron 展开目录压缩成 ZIP，解压后直接运行「米家桌面 · 流光.exe」。
// 不再生成会自解压到临时目录的单文件 portable exe；使用 PowerShell 自带的 Compress-Archive，
// 不依赖额外的压缩工具。
const quote = (value) => `'${value.replace(/'/g, "''")}'`
const command = [
  "$ErrorActionPreference='Stop'",
  `$src = ${quote(unpacked)}`,
  `$dst = ${quote(output)}`,
  "Compress-Archive -Path (Join-Path $src '*') -DestinationPath $dst -CompressionLevel Optimal",
].join('; ')
try {
  execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', command], { stdio: 'inherit', windowsHide: true })
} catch (error) {
  console.error('生成绿色解压版失败：', error.message)
  process.exit(1)
}
console.log(`已生成绿色解压版 release/${path.basename(output)}（${fs.statSync(output).size} 字节）`)

import { createHash } from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'))
const releaseDir = path.join(root, 'release')
const names = [`MiHomeGlass-${pkg.version}-Setup.exe`, `MiHomeGlass-${pkg.version}-Portable.exe`, `MiHomeGlass-${pkg.version}-Source.zip`]
const lines = []
for (const name of names) {
  const file = path.join(releaseDir, name)
  if (!fs.existsSync(file)) { console.log(`skip ${name}（尚未构建）`); continue }
  const hash = createHash('sha256').update(fs.readFileSync(file)).digest('hex')
  lines.push(`${hash}  ${name}`)
  console.log(`${hash}  ${name}`)
}
if (lines.length === 0) { console.error('没有找到可计算校验和的安装包、便携版或源码归档，请先生成构建产物。'); process.exit(1) }
fs.writeFileSync(path.join(releaseDir, 'SHA256SUMS.txt'), lines.join('\n') + '\n', 'utf8')
console.log(`已写入 release/SHA256SUMS.txt（${lines.length} 个文件）`)

import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'))
const version = pkg.version
const changelog = fs.readFileSync(path.join(root, 'CHANGELOG.md'), 'utf8').replace(/\r\n/g, '\n')
const escaped = version.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const heading = new RegExp(`^## \\[${escaped}\\][^\\n]*\\n`, 'm')
const match = heading.exec(changelog)
if (!match) {
  console.error(`CHANGELOG.md 中没有找到版本 ${version} 的条目（## [${version}]）。请先补充本版更新说明。`)
  process.exit(1)
}
const start = match.index + match[0].length
const rest = changelog.slice(start)
const next = rest.search(/^## /m)
const body = (next === -1 ? rest : rest.slice(0, next)).trim()
if (!body) {
  console.error(`CHANGELOG.md 的 ${version} 条目为空，无法生成 Release 说明。`)
  process.exit(1)
}
const notes = [
  `## 米家桌面 · 流光 v${version}`,
  '',
  body,
  '',
  '## 下载',
  '',
  '| 文件 | 说明 |',
  '| --- | --- |',
  '| `MiHomeGlass-' + version + '-Setup.exe` | 安装版（NSIS，可选安装目录，创建快捷方式） |',
  '| `MiHomeGlass-' + version + '-Green.zip` | 绿色解压版（解压即用，无需安装） |',
  '| `MiHomeGlass-' + version + '-Source.zip` | 完整对应源代码（GPL-3.0-or-later） |',
  '| `SHA256SUMS.txt` | SHA-256 校验值 |',
  '',
  '> 本构建未进行代码签名；Windows SmartScreen 可能提示，请先核对 SHA-256 再选择「仍要运行」。',
  '> 独立开发的非官方第三方客户端，与小米公司没有隶属关系。',
  '',
  '## 许可与源码',
  '',
  '本项目整体以 **GPL-3.0-or-later** 许可证发布，Copyright (C) 2026 lyhxx。安装包内 `resources/legal/` 含 LICENSE、NOTICE 与第三方声明；对应源代码见本页源码归档和仓库对应标签。',
  '',
  'This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It is distributed WITHOUT ANY WARRANTY. See the GNU General Public License for more details.',
  ''
].join('\n')
const output = path.join(root, '.release-notes.md')
fs.writeFileSync(output, notes, 'utf8')
console.log(`已从 CHANGELOG.md 生成 .release-notes.md（v${version}，${body.length} 字符）`)
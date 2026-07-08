/**
 * 将 agent/*.js 压缩写入 agent/packed/，供生成器 ?raw 引用（瘦身、去注释）。
 * 修改 agent/background.js 或 content.js 后请执行：node scripts/pack-agent.mjs（或 cd frontend && npm run dev/build，会自动打包）
 *
 * esbuild 是 frontend 的依赖；此处从 frontend 包解析，避免 scripts/ 目录下 bare import 找不到。
 */
import { createRequire } from 'node:module'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const requireFromFrontend = createRequire(pathToFileURL(join(root, 'frontend', 'package.json')).href)
const esbuild = requireFromFrontend('esbuild')

async function packOne(name) {
  const inPath = join(root, 'agent', name)
  const outPath = join(root, 'agent', 'packed', name)
  const code = readFileSync(inPath, 'utf8')
  // 不用 minifySyntax：避免 true→!0 等导致生成器里对 _hb/_huj 的字符串替换失效
  const r = await esbuild.transform(code, {
    loader: 'js',
    minifyWhitespace: true,
    minifySyntax: false,
    minifyIdentifiers: false,
    legalComments: 'inline',
    target: 'es2020',
  })
  mkdirSync(dirname(outPath), { recursive: true })
  writeFileSync(outPath, r.code, 'utf8')
}

await packOne('background.js')
await packOne('content.js')
console.log('[pack-agent] agent/packed/background.js + content.js')

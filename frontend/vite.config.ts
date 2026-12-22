import { createHash } from 'node:crypto'
import { readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath, URL } from 'node:url'

import { defineConfig, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'
import vueDevTools from 'vite-plugin-vue-devtools'

/** Depois do build, escreve dist/sw.js: o pwa/sw.js com a lista e o hash dos ficheiros. */
function serviceWorker(): Plugin {
  let dist = ''
  return {
    name: 'clinica-service-worker',
    apply: 'build',
    configResolved(config) {
      dist = resolve(config.root, config.build.outDir)
    },
    closeBundle() {
      const ficheiros = readdirSync(dist, { recursive: true, withFileTypes: true })
        .filter((f) => f.isFile() && f.name !== 'sw.js')
        .map((f) => resolve(f.parentPath, f.name))
        .sort()
      const modelo = readFileSync(fileURLToPath(new URL('./pwa/sw.js', import.meta.url)), 'utf8')
      const hash = createHash('sha256').update(modelo)
      for (const f of ficheiros) hash.update(f.slice(dist.length)).update(readFileSync(f))
      const urls = ficheiros.map((f) => f.slice(dist.length).replaceAll('\\', '/'))
      writeFileSync(
        resolve(dist, 'sw.js'),
        modelo
          .replace('__VERSAO__', `clinica-${hash.digest('hex').slice(0, 12)}`)
          .replace("['__FICHEIROS__']", JSON.stringify(urls)),
      )
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [
    vue(),
    vueDevTools(),
    serviceWorker(),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
})

import path from 'node:path'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import {
  excelImportErrors,
  excelImportOptimizer,
} from './vite/excelImportErrors.mjs'

const rootDir = fileURLToPath(new URL('.', import.meta.url))
const antdRender = path.join(rootDir, 'src/patches/rc-util-react-render.js')

export default defineConfig({
  plugins: [excelImportErrors(), react()],
  resolve: {
    alias: {
      'rc-util/es/React/render': antdRender,
      'rc-util/lib/React/render': antdRender,
    },
  },
  optimizeDeps: {
    rolldownOptions: {
      plugins: [excelImportOptimizer()],
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import pkg from './package.json'

// Pill-ot Stats (S4): its own app with Knows' look. Dev: /api goes to the Stats service on
// :8792 (webapp/stats/backend). Production: that service serves this build from "/", so
// the page and the API share one origin (stats.pill-ot.com).
export default defineConfig({
  plugins: [react()],
  define: { __BUILD_VERSION__: JSON.stringify(pkg.version) },
  // fs.allow: the product search is Knows' own file, one app over.
  server: { port: 5174, proxy: { '/api': 'http://localhost:8792' }, fs: { allow: ['../..'] } },
})

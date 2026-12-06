import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import pkg from './package.json'

// Dev: proxy API calls to the FastAPI backend on :8000 so the frontend can use
// same-origin relative paths (/chat, /config). In production, set VITE_API_BASE
// to the backend URL, or serve both behind one origin.
export default defineConfig({
  plugins: [react()],
  // Baked in so the running bundle can recognise itself as stale. /config is proxied
  // and never cached, so its version is the truth; this is what the bundle believes it
  // is. They disagree only when a browser is serving an old bundle out of cache — which
  // happened to real users on the 6.2 release and is invisible from the inside: nothing
  // looks broken, the numbers are just quietly wrong. Kept in step with ENGINE_VERSION
  // by the one-number-across-the-stack convention (see CLAUDE.md).
  define: { __BUILD_VERSION__: JSON.stringify(pkg.version) },
  server: {
    proxy: {
      '/chat': 'http://localhost:8000',
      '/config': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
      '/document': 'http://localhost:8000',          // 8.18.0: an attached document (also /document_clear)
    },
  },
})

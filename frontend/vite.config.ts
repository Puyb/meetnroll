import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

// La SPA est servie par Django (django-vite) : en developpement depuis ce serveur Vite,
// en production depuis les fichiers construits dans ../frontend_dist (collectes sous /static/).
export default defineConfig({
  plugins: [vue()],
  base: '/static/',
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    origin: 'http://localhost:5173',
  },
  build: {
    manifest: 'manifest.json',
    outDir: '../frontend_dist',
    emptyOutDir: true,
    rollupOptions: { input: 'src/main.ts' },
  },
})

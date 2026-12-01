import { existsSync } from 'node:fs'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  define: {__LOGO_AVAILABLE__: JSON.stringify(existsSync(new URL('./public/logo.webp', import.meta.url)))},
  plugins: [VitePWA({
    registerType: 'prompt',
    workbox: {navigateFallback: null, globPatterns: ['index.html', '**/*.{css,png,webp}']},
    manifest: {
      name: 'Conecta BR', short_name: 'Conecta BR', lang: 'pt-BR', start_url: '/',
      display: 'standalone', theme_color: '#101010', background_color: '#050505',
      icons: [
        {src: '/icon-192.png', sizes: '192x192', type: 'image/png'},
        {src: '/icon-512.png', sizes: '512x512', type: 'image/png'},
        ...(existsSync(new URL('./public/icon-maskable.png', import.meta.url)) ? [
          {src: '/icon-maskable.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' as const}
        ] : [])
      ]
    }
  })],
  server: {proxy: {'/api': 'http://127.0.0.1:8765', '/_matrix': 'http://127.0.0.1:8765'}},
})

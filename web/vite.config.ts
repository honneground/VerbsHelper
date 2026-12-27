import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { VitePWA } from 'vite-plugin-pwa';
import path from 'path';
import { readFileSync } from 'fs';

const pkg = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf-8'));

// https://vitejs.dev/config/
export default defineConfig({
  define: {
    __APP_VERSION__: JSON.stringify(pkg.version)
  },
  // GitHub Pages repository subpath
  base: process.env.NODE_ENV === 'production' ? '/VerbsHelper/' : '/',
  plugins: [
    vue(),
    VitePWA({
      registerType: 'prompt',
      workbox: {
        // Practice offline from the first visit, without a reload.
        clientsClaim: true,
        globPatterns: ['**/*.{js,css,html,webmanifest}', 'question-bank/*.json'],
        maximumFileSizeToCacheInBytes: 5 * 1024 * 1024
      },
      includeAssets: [
        'favicon.ico',
        'apple-touch-icon.png',
        'pwa-192x192.png',
        'pwa-512x512.png',
        'logo.svg',
        'data-licenses.txt'
      ],
      manifest: {
        name: 'Nihongo Katsuyo',
        short_name: 'Nihongo Katsuyo',
        description: 'Offline Japanese Verb & Adjective Inflection Practice Tool',
        theme_color: '#111318',
        background_color: '#111318',
        display: 'standalone',
        orientation: 'portrait',
        icons: [
          {
            src: 'pwa-192x192.png',
            sizes: '192x192',
            type: 'image/png',
            purpose: 'any'
          },
          {
            src: 'pwa-192x192.png',
            sizes: '192x192',
            type: 'image/png',
            purpose: 'maskable'
          },
          {
            src: 'pwa-512x512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'any'
          },
          {
            src: 'pwa-512x512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable'
          }
        ]
      }
    })
  ],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
      '@data': path.resolve(__dirname, '../data')
    }
  },
  build: {
    chunkSizeWarningLimit: 3000
  }
});

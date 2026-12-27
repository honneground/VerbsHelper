import { defineConfig } from 'vitest/config';
import path from 'path';
import { readFileSync } from 'fs';

// Kept separate from vite.config.ts: Vitest ships its own Vite copy, and the
// PWA/Vue plugins are not needed for the unit tests.
const pkg = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf-8'));

export default defineConfig({
  define: {
    __APP_VERSION__: JSON.stringify(pkg.version)
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
      '@data': path.resolve(__dirname, '../data')
    }
  },
  test: {
    environment: 'node',
    include: ['tests/**/*.test.ts']
  }
});

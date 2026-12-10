import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Сборка кладёт результат в ../static, откуда Flask отдаёт сайт.
export default defineConfig({
  plugins: [react()],
  base: '/',
  build: {
    outDir: '../static',
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:5000',
    },
  },
});

import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

// Solo para leer SIM_BACKEND al arrancar Vite (el proyecto no incluye los tipos de Node).
declare const process: { env: Record<string, string | undefined> };

// Backend al que apunta el proxy de desarrollo. Las pruebas e2e usan uno propio (playwright.config.ts).
const BACKEND = process.env.SIM_BACKEND ?? 'http://localhost:8000';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': {
        target: BACKEND,
        changeOrigin: true,
      },
      '/ws': {
        target: BACKEND,
        ws: true,
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/pruebas/setup.ts'],
    css: true,
    include: ['src/**/*.test.{ts,tsx}'],
  },
});

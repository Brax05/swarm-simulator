import { defineConfig, devices } from '@playwright/test';

// e2e sin GPU: backend en modo mock con una corrida real importada (e2e/servidor.sh) y el
// frontend de desarrollo apuntando a él. Puertos propios para no chocar con `./iniciar.sh`.
const BACKEND = 8010;
const FRONTEND = 5180;

export default defineConfig({
  testDir: 'e2e',
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'github' : 'list',
  use: {
    baseURL: `http://localhost:${FRONTEND}`,
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: './e2e/servidor.sh',
      url: `http://localhost:${BACKEND}/api/salud`,
      env: { E2E_PUERTO_BACKEND: String(BACKEND) },
      timeout: 120_000,
      reuseExistingServer: false,
    },
    {
      command: `npx vite --port ${FRONTEND} --strictPort`,
      url: `http://localhost:${FRONTEND}`,
      env: { SIM_BACKEND: `http://localhost:${BACKEND}` },
      timeout: 60_000,
      reuseExistingServer: false,
    },
  ],
});

import { defineConfig } from '@playwright/test'

const API_PORT = 8010
const FRONTEND_PORT = 4173
const API_BASE_URL = `http://127.0.0.1:${API_PORT}`
const FRONTEND_BASE_URL = `http://127.0.0.1:${FRONTEND_PORT}`

export default defineConfig({
  testDir: './tests',
  timeout: 45_000,
  expect: {
    timeout: 10_000,
  },
  fullyParallel: false,
  reporter: 'list',
  use: {
    baseURL: FRONTEND_BASE_URL,
    headless: true,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  webServer: [
    {
      command: '.\\.venv\\Scripts\\python.exe -m uvicorn backend_app:app --host 127.0.0.1 --port 8010',
      cwd: '..',
      url: `${API_BASE_URL}/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...process.env,
        API_HOST: '127.0.0.1',
        API_PORT: String(API_PORT),
        AUTH_ENABLED: 'true',
        APP_API_KEY: 'playwright-test-key',
        ALLOW_INSECURE_DEV_AUTH: 'false',
        DEFAULT_ACTOR_ROLE: 'CEO',
        WRITE_ALLOWED_ROLES: 'CEO,ADMIN',
        SCHEDULER_ENABLED: 'false',
        DATABASE_URL: 'sqlite:///data/playwright-e2e.db',
        CORS_ALLOWED_ORIGINS: `${FRONTEND_BASE_URL},http://localhost:${FRONTEND_PORT}`,
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${FRONTEND_PORT} --strictPort`,
      cwd: '.',
      url: FRONTEND_BASE_URL,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...process.env,
        VITE_API_BASE_URL: API_BASE_URL,
      },
    },
  ],
})

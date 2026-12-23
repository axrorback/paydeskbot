import { randomInt } from 'node:crypto'
import { defineConfig, devices } from '@playwright/test'

const python = process.env.E2E_PYTHON ?? 'python'
const reuseExistingServer = !process.env.CI

// Har bir yurishda yangi administrator: baza tozalanmagan bo'lsa ham test ishlaydi.
process.env.E2E_ADMIN_ID ??= String(randomInt(1_000_000, 900_000_000))
process.env.TELEGRAM_BOT_TOKEN ??= '123456:E2E-TOKEN'
export default defineConfig({
  testDir: 'e2e',
  globalSetup: './e2e/setup.ts',
  timeout: 90_000,
  expect: { timeout: 10_000 },
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  reporter: process.env.CI ? [['github'], ['html', { open: 'never' }]] : 'list',
  use: { baseURL: 'http://localhost:4173', actionTimeout: 10_000, trace: 'retain-on-failure', locale: 'uz-UZ', timezoneId: 'Asia/Tashkent' },
  projects: [
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } } },
  ],
  webServer: [
    {
      command: `${python} manage.py migrate --noinput && ${python} manage.py runserver 8000 --noreload`,
      cwd: '../backend',
      url: 'http://localhost:8000/health/ready/',
      timeout: 60_000,
      reuseExistingServer,
      env: { ...process.env, THROTTLE_AUTH: '100/min', THROTTLE_USER: '2000/min' } as Record<string, string>,
    },
    { command: 'npx vite preview --strictPort', url: 'http://localhost:4173', timeout: 30_000, reuseExistingServer },
  ],
})

import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './web/tests',
  timeout: 75000,
  expect: {timeout: 15000},
  workers: 1,
  use: {
    baseURL:'http://127.0.0.1:18766',
    launchOptions: {executablePath:process.env.PDT_CHROMIUM}
  },
  webServer:{
    command:'python -m http.server 18766 --bind 127.0.0.1 --directory site',
    url:'http://127.0.0.1:18766',
    stderr:'ignore'
  }
})

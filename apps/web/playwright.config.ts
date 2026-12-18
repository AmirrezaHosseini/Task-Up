import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir:'./tests',
  workers:1,
  timeout:45000,
  use:{channel:'chrome',baseURL:process.env.CLICKUP_TEST_URL,viewport:{width:1440,height:940},screenshot:'only-on-failure',actionTimeout:7000},
  reporter:'list',
})

import { defineConfig, devices } from '@playwright/test';
if (!process.env.GCA_AUDIT_ORIGIN || !process.env.GCA_AUDIT_USER?.startsWith('qa-')) throw Error('Isolated production audit account required');
export default defineConfig({
  testDir: './integration', testMatch: process.env.GCA_AUDIT_SPEC || 'management-crud.spec.ts', workers: 1, retries: 0,
  outputDir: './integration-results/production-crud',
  use: {baseURL: process.env.GCA_AUDIT_ORIGIN, ...devices['Desktop Chrome'], trace: 'off', screenshot: 'off'},
});

/**
 * The end-to-end suite (AC-ui-3).
 *
 * It runs against a real backend and a real database, because the case it
 * proves is that the whole chain works: ingest bars, build a strategy, run a
 * backtest, read the result. Nothing here is mocked, which is also why this
 * suite is not part of `make check-web`.
 *
 * Install it first: `npm install -D @playwright/test && npx playwright install`.
 */
import { defineConfig } from '@playwright/test';

const DEV_PORT = Number(process.env.VITE_DEV_PORT ?? 5173);
const BASE_URL = `http://127.0.0.1:${String(DEV_PORT)}`;
const SERVER_TIMEOUT_MS = 120_000;
/**
 * A case here waits for the real worker to finish a real backtest, not for a
 * render, so the per-test limit has to be the job's and not Playwright's
 * 30-second default: an expectation given a longer timeout than the test it
 * runs in can never reach it.
 */
const TEST_TIMEOUT_MS = 300_000;

export default defineConfig({
  testDir: './tests/e2e',
  timeout: TEST_TIMEOUT_MS,
  use: { baseURL: BASE_URL },
  webServer: {
    command: 'npm run dev',
    url: BASE_URL,
    reuseExistingServer: true,
    timeout: SERVER_TIMEOUT_MS,
  },
});

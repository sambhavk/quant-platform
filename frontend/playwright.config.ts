/**
 * The end-to-end suite.
 *
 * It runs against a real backend and a real database, because the case it
 * proves is that the whole chain works: ingest bars, build a strategy, run a
 * backtest, read the result. Nothing here is mocked, which is also why this
 * suite is not part of `make check-web`.
 *
 * Install it first: `npm install -D @playwright/test && npx playwright install`.
 *
 * Start the dev server yourself before running it, in a shell you can see and
 * stop: `npm run dev`. There is deliberately no `webServer` block, because a
 * server Playwright starts is a server nobody owns: detached `npm run dev`
 * processes reparented to pid 1, outlived the session that spawned them, and
 * held 14.3 GB until the machine ran out of memory. If the port is not
 * listening the first navigation fails with a connection refusal naming
 * BASE_URL, which is the intended loud failure.
 */
import { defineConfig } from '@playwright/test';

const DEV_PORT = Number(process.env.VITE_DEV_PORT ?? 5173);
const BASE_URL = `http://127.0.0.1:${String(DEV_PORT)}`;
/**
 * One worker, not the `ncpu / 2` default. Each case drives a real backend and
 * a real worker, so parallel cases multiply resident memory rather than
 * wall-clock savings, and that is what exhausted the machine.
 */
const WORKER_COUNT = 1;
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
  workers: WORKER_COUNT,
  use: { baseURL: BASE_URL },
});

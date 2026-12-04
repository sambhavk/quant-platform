import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// The dev server proxies /api to the backend so the browser makes same-origin
// requests: the platform is local-only and has no authentication, so nothing
// should be reachable cross-origin.
const API_PREFIX = '/api';
// `/health` is the one backend path outside the API prefix (it is a liveness
// probe, so it must answer even when the prefixed routers do not), which means
// the proxy has to name it: left out, the dev server answers it with the SPA's
// own index page and the rail reports the API unreachable while it is running.
const HEALTH_PATH = '/health';
const BACKEND_ORIGIN = 'http://127.0.0.1:8000';
// The port the task's test namespace names, so two checkouts can run at once.
const DEV_PORT = Number(process.env.VITE_DEV_PORT ?? 5173);
// Bound explicitly rather than left on vite's `localhost`, which resolves to
// ::1 first and then listens on that address alone: the end-to-end suite and
// the backend both address loopback as 127.0.0.1, and a dev server reachable
// only over IPv6 is a dev server neither of them can reach.
const DEV_HOST = '127.0.0.1';
// Vitest's fork pool is uncapped by default, so on this 10-core machine a test
// run fanned out to one fork per core; that was part of an out-of-memory that
// hung the machine. Two forks keep the suite parallel and the footprint bounded.
const MAX_TEST_FORKS = 2;

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { host: DEV_HOST, port: DEV_PORT, proxy: { [API_PREFIX]: BACKEND_ORIGIN, [HEALTH_PATH]: BACKEND_ORIGIN } },
  test: {
    // Only the component suite: `tests/e2e` is Playwright's, and it needs a
    // real backend rather than jsdom.
    include: ['src/**/*.test.{ts,tsx}'],
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    css: true,
    pool: 'forks',
    poolOptions: { forks: { maxForks: MAX_TEST_FORKS } },
  },
});

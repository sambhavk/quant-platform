/**
 * The app shell: one query client, one router, one left rail (S-12).
 *
 * Routing is by screen rather than by resource, because the twelve locked
 * screens are the product's vocabulary and the rail is the pipeline - research
 * now, paper and live later.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from '@/components/app-shell';
import { LIST_STALE_TIME_MS } from '@/constants/config';
import { ROUTES } from '@/constants/routes';
import { ComparePage } from '@/pages/compare-page';
import { GatePage } from '@/pages/gate-page';
import { IndicatorPage } from '@/pages/indicator-page';
import { IndicatorsPage } from '@/pages/indicators-page';
import { ManualBuilderPage } from '@/pages/manual-builder-page';
import { MlBuilderPage } from '@/pages/ml-builder-page';
import { PlotPage } from '@/pages/plot-page';
import { RunPage } from '@/pages/run-page';
import { RunsPage } from '@/pages/runs-page';
import { StrategiesPage } from '@/pages/strategies-page';
import { SystemPage } from '@/pages/system-page';
import { TickersPage } from '@/pages/tickers-page';

const NO_RETRY = false;

export const queryClientOptions = {
  defaultOptions: {
    queries: {
      staleTime: LIST_STALE_TIME_MS,
      // A refusal is an answer, not a transient failure: retrying a 422 would
      // only ask the same wrong question again and delay the error state.
      retry: NO_RETRY,
      refetchOnWindowFocus: NO_RETRY,
    },
  },
};

/**
 * One client for the process. Built outside the component because a client
 * built in the body would be replaced on any re-render, taking every cached
 * answer with it.
 */
const queryClient = new QueryClient(queryClientOptions);

export const App = () => (
  <QueryClientProvider client={queryClient}>
    <BrowserRouter>
      <AppShell>
        <Routes>
          <Route path="/" element={<Navigate to={ROUTES.tickers} replace />} />
          <Route path={ROUTES.tickers} element={<TickersPage />} />
          <Route path={ROUTES.plot} element={<PlotPage />} />
          <Route path={ROUTES.indicators} element={<IndicatorsPage />} />
          <Route path={ROUTES.indicator} element={<IndicatorPage />} />
          <Route path={ROUTES.strategies} element={<StrategiesPage />} />
          <Route path={ROUTES.newManual} element={<ManualBuilderPage />} />
          <Route path={ROUTES.buildManual} element={<ManualBuilderPage />} />
          <Route path={ROUTES.newMl} element={<MlBuilderPage />} />
          <Route path={ROUTES.buildMl} element={<MlBuilderPage />} />
          <Route path={ROUTES.gate} element={<GatePage />} />
          <Route path={ROUTES.runs} element={<RunsPage />} />
          <Route path={ROUTES.run} element={<RunPage />} />
          <Route path={ROUTES.compare} element={<ComparePage />} />
          <Route path={ROUTES.system} element={<SystemPage />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  </QueryClientProvider>
);

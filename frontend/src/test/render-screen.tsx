/**
 * The one way a component test mounts a screen.
 *
 * A screen is a router child that reads through react-query, so a test that
 * builds those two by hand is testing its own wiring. `retry: false` matters:
 * a refusal is an answer, and a test that retried would wait for a second one.
 */
import type { ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { render } from '@testing-library/react';

export interface RouteAt {
  /** The route pattern the screen is mounted at, so its params resolve. */
  path: string;
  /** The URL the test starts at. */
  at: string;
}

export const renderScreen = (screen: ReactNode, route?: RouteAt) => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      {route === undefined ? (
        <MemoryRouter>{screen}</MemoryRouter>
      ) : (
        <MemoryRouter initialEntries={[route.at]}>
          <Routes>
            <Route path={route.path} element={screen} />
          </Routes>
        </MemoryRouter>
      )}
    </QueryClientProvider>,
  );
};

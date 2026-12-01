/**
 * AC-ui-1 (R-12): the runs list renders a different thing while pending, on a
 * refusal, and on an empty page.
 *
 * The service module is the mock boundary: component behavior must not depend
 * on a running backend, and mocking anything deeper would test react-query.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import { renderScreen } from '@/test/render-screen';
import { COPY } from '@/constants/copy';
import { ApiError } from '@/services/api-error';
import { listRuns } from '@/services/run-service';
import { RunsPage } from '@/pages/runs-page';
import type { Page, RunSummary } from '@/types/domain';

vi.mock('@/services/run-service', () => ({
  listRuns: vi.fn(),
  runExportUrl: vi.fn(() => ''),
}));
vi.mock('@/services/strategy-service', () => ({
  listStrategies: vi.fn(() => Promise.resolve(emptyPage())),
}));

const mockedListRuns = vi.mocked(listRuns);

const emptyPage = (): Page<RunSummary> => ({ items: [], total: 0, limit: 50, offset: 0 });

const NEVER_ANSWERS = new Promise<Page<RunSummary>>(() => undefined);
const REFUSAL_CODE = 'ERR_UNSORTABLE_METRIC';
const REFUSAL_STATUS = 422;

describe('the runs list', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows the loading state while the first read is in flight', () => {
    mockedListRuns.mockReturnValue(NEVER_ANSWERS);
    renderScreen(<RunsPage />);
    expect(screen.getByLabelText(COPY.states.loadingLabel)).toBeInTheDocument();
  });

  it('shows the error_code and a retry control when the read is refused', async () => {
    mockedListRuns.mockRejectedValue(
      new ApiError(REFUSAL_STATUS, {
        error_code: REFUSAL_CODE,
        message: 'That metric cannot be sorted on.',
      }),
    );
    renderScreen(<RunsPage />);
    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(REFUSAL_CODE);
    });
    expect(screen.getByRole('button', { name: COPY.states.retry })).toBeInTheDocument();
  });

  it('shows the empty sentence when the page holds no run', async () => {
    mockedListRuns.mockResolvedValue(emptyPage());
    renderScreen(<RunsPage />);
    expect(await screen.findByText(COPY.runs.empty)).toBeInTheDocument();
  });
});

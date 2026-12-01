/**
 * AC-ui-3 (R-7): a symbol, its bars, a manual strategy and a backtest, end to
 * end, finishing on a run detail page that draws the equity curve and the
 * metric grid.
 *
 * It needs the API and the worker running (`make api`, `make worker`) and a
 * seeded symbol (`make seed`): the run is executed by the real worker, so the
 * wait below is for a job and not for a render.
 */
import { expect, test } from '@playwright/test';

const SEEDED_SYMBOL = process.env.E2E_SYMBOL ?? 'RELIANCE';

/**
 * The backtest window, which must sit inside what `make seed` ingested and
 * leave warmup history in front of it: the seed covers 2022-01-03 to
 * 2023-06-30 and this window is its second year.
 */
const WINDOW_START = process.env.E2E_WINDOW_START ?? '2023-01-02';
const WINDOW_END = process.env.E2E_WINDOW_END ?? '2023-06-30';

/** One indicator and one condition on it: the smallest saveable rule set. */
const SEEDED_INDICATOR = 'Relative Strength Index';
const ENTRY_OPERATOR = 'crosses below';
const ENTRY_THRESHOLD = '30';

/**
 * A strategy name is unique among active strategies, so the name carries the
 * moment it ran: the suite has to be re-runnable against a database it
 * has already written to, and deleting the previous run's strategy would make
 * the test destructive.
 */
const strategyName = (): string => `End to end reversion ${String(Date.now())}`;
const RUN_TIMEOUT_MS = 180_000;

test('a manual strategy runs a backtest and shows its result', async ({ page }) => {
  await page.goto('/tickers');
  await expect(page.getByRole('heading', { name: 'Tickers', exact: true })).toBeVisible();
  await expect(page.getByText(SEEDED_SYMBOL).first()).toBeVisible();

  await page.goto('/strategies');
  await page.getByRole('button', { name: 'New manual strategy' }).click();
  await page.getByLabel('Name').fill(strategyName());
  await page.getByLabel('Ticker').selectOption({ label: SEEDED_SYMBOL });
  await page.getByRole('button', { name: 'Create strategy' }).click();

  await expect(page.getByRole('tab', { name: 'Rules' })).toBeVisible();

  // A version with an empty rule group is refused, so the draft is given one
  // real condition: an indicator to read, then a condition on its column.
  await page.getByRole('checkbox', { name: SEEDED_INDICATOR }).check();
  await page.getByRole('button', { name: 'Add condition' }).first().click();
  await page
    .getByLabel('Operator', { exact: true })
    .first()
    .selectOption({ label: ENTRY_OPERATOR });
  await page.getByLabel('Threshold', { exact: true }).first().fill(ENTRY_THRESHOLD);

  const saveVersion = page.getByRole('button', { name: /^Save as v/ });
  await expect(saveVersion).toBeEnabled();
  await saveVersion.click();

  // The builder is remounted on the version it just saved, so the next save is
  // v2. Waiting for that label is waiting for the save to have landed: moving
  // on straight away races the remount, which unmounts the tab being clicked.
  await expect(page.getByRole('button', { name: /^Save as v2/ })).toBeVisible();

  await page.getByRole('tab', { name: /^Backtest/ }).click();
  await page.getByLabel('Version to run').selectOption({ index: 1 });
  await page.getByLabel('From', { exact: true }).fill(WINDOW_START);
  await page.getByLabel('To', { exact: true }).fill(WINDOW_END);
  await page.getByRole('button', { name: 'Run backtest' }).click();

  const runLink = page.getByRole('link', { name: /^\d+$/ }).first();
  await expect(runLink).toBeVisible({ timeout: RUN_TIMEOUT_MS });
  await runLink.click();

  await expect(page.getByRole('heading', { name: /^Run \d+/ })).toBeVisible();
  await page.getByRole('tab', { name: /^Equity/ }).click();
  await expect(page.getByRole('img')).toBeVisible();
});

/**
 * Where a saved version's three periods are, including the one it does not
 * store (S-25.2 G-4).
 *
 * A version stores where training and validation end and nothing else, so the
 * test window has to be planned: it starts the purge gap after validation
 * ends - a count of sessions on the exchange's calendar, not arithmetic a
 * browser can do - and runs to the last session asked for. The server plans
 * it, here, for every screen that needs to name it: the gate confirms a model
 * and runs that window, and the Backtest tab offers it as a period to run.
 *
 * The default end is the last session the ticker actually holds rather than
 * today, because today is not a session until its bar exists and the calendar
 * refuses a date it has never seen.
 */
import { useState } from 'react';
import { SPLIT_KEY } from '@/constants/config';
import { usePeriodSet } from '@/hooks/use-period-set';
import { useSymbols } from '@/hooks/use-symbols';
import type { PeriodSet, PeriodWindow } from '@/types/domain';

const NO_SESSION = '';

/** The boundaries a version stores, as the screens hold them. */
export interface VersionWindows {
  trainingStart: string | null | undefined;
  trainingEnd: string | null | undefined;
  validationEnd: string | null | undefined;
}

const sessionOf = (bound: string | null | undefined): string => bound ?? NO_SESSION;

export const useVersionPeriodSet = (
  symbol: string | null | undefined,
  windows: VersionWindows | null,
) => {
  const [chosenLastSession, setChosenLastSession] = useState<string | null>(null);
  const symbols = useSymbols();

  const lastBarDate =
    symbols.data?.items.find((one) => one.symbol === symbol)?.last_bar_date ?? null;
  const lastSession = chosenLastSession ?? lastBarDate ?? NO_SESSION;

  const periodSet = usePeriodSet({
    symbol: symbol ?? null,
    firstSession: sessionOf(windows?.trainingStart),
    lastSession,
    splitKey: SPLIT_KEY.custom,
    trainingEnd: sessionOf(windows?.trainingEnd),
    validationEnd: sessionOf(windows?.validationEnd),
  });

  const planned: PeriodSet | null = periodSet.data ?? null;
  const testWindow: PeriodWindow | null = planned?.test ?? null;

  return {
    planned,
    testWindow,
    lastSession,
    setLastSession: setChosenLastSession,
    isPending: periodSet.isPending,
    error: periodSet.error,
    refetch: () => void periodSet.refetch(),
  };
};

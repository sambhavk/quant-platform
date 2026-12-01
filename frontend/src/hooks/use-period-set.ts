/**
 * The split the Periods tab draws, as the server plans it (S-25.2 G-4).
 *
 * Session counts and purge gaps are facts about the exchange's own calendar,
 * so the preview is asked for rather than computed: the ribbon shows what a
 * search would actually be fitted and scored on, not a fraction of a date
 * range.
 */
import { useQuery } from '@tanstack/react-query';
import { SPLIT_KEY } from '@/constants/config';
import { planPeriodSet } from '@/services/market-data-service';

const PERIOD_SET_KEY = 'period-set';

const EMPTY_KEY = '';

export interface PeriodSetSpan {
  symbol: string | null;
  firstSession: string;
  lastSession: string;
  splitKey: string;
  trainingEnd: string;
  validationEnd: string;
}

const isCustomReady = (span: PeriodSetSpan): boolean =>
  span.splitKey !== SPLIT_KEY.custom ||
  (span.trainingEnd !== EMPTY_KEY && span.validationEnd !== EMPTY_KEY);

/** Whether the preview can be asked for at all, which the tab also explains. */
export const isPeriodSetReady = (span: PeriodSetSpan): boolean =>
  span.symbol !== null &&
  span.symbol !== EMPTY_KEY &&
  span.firstSession !== EMPTY_KEY &&
  span.lastSession !== EMPTY_KEY &&
  span.splitKey !== EMPTY_KEY &&
  isCustomReady(span);

export const usePeriodSet = (span: PeriodSetSpan) =>
  useQuery({
    queryKey: [PERIOD_SET_KEY, span],
    enabled: isPeriodSetReady(span),
    queryFn: () =>
      planPeriodSet({
        symbol: span.symbol ?? EMPTY_KEY,
        startDate: span.firstSession,
        endDate: span.lastSession,
        splitKey: span.splitKey,
        trainingEnd: span.trainingEnd === EMPTY_KEY ? undefined : span.trainingEnd,
        validationEnd: span.validationEnd === EMPTY_KEY ? undefined : span.validationEnd,
      }),
  });

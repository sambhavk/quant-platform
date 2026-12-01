/**
 * The span the plot screen is looking at, and what it would cost to draw it.
 *
 * The plan is read before anything is fetched, so the caption can say how many
 * sessions a press of Plot this span would download and reach back for
 * (S-25.2 G-2). It is a separate read from the frame because it is the thing
 * the person decides on.
 *
 * The span's own rules live here too: which days bound it by default, and
 * whether it is complete enough to ask the server about at all. A span with a
 * cleared date or a reversed order is refused here rather than earning a 422.
 */
import { useQuery } from '@tanstack/react-query';
import { COPY_PLOT } from '@/constants/copy-plot';
import { formatCount } from '@/constants/formats';
import { QUERY_KEYS } from '@/constants/query-keys';
import { planBarFetch } from '@/services/market-data-service';
import { previewIndicators } from '@/services/catalog-service';
import type { BarFetchPlan } from '@/types/domain';

export interface PlotSpan {
  symbol: string;
  startDate: string;
  endDate: string;
  indicatorConfigIds: number[];
}

const EMPTY_DATE = '';
const ISO_DATE_PAD = 2;
const MONTH_OFFSET = 1;
const ISO_DATE_SEPARATOR = '-';

/**
 * A calendar day as the date inputs and the backend both write it, read in
 * the viewer's own zone: `toISOString` would name yesterday's or tomorrow's
 * day for anyone whose offset is not UTC.
 */
export const localIsoDate = (moment: Date): string => {
  const year = String(moment.getFullYear());
  const month = String(moment.getMonth() + MONTH_OFFSET).padStart(ISO_DATE_PAD, '0');
  const day = String(moment.getDate()).padStart(ISO_DATE_PAD, '0');
  return [year, month, day].join(ISO_DATE_SEPARATOR);
};

export const todayIso = (): string => localIsoDate(new Date());

export const isoDaysAgo = (days: number): string => {
  const moment = new Date();
  moment.setDate(moment.getDate() - days);
  return localIsoDate(moment);
};

/**
 * Whether the span is worth asking the server about: a ticker, two dates, and
 * the start on or before the end.
 */
export const isSpanComplete = (span: PlotSpan): boolean =>
  span.symbol !== '' &&
  span.startDate !== EMPTY_DATE &&
  span.endDate !== EMPTY_DATE &&
  span.startDate <= span.endDate;

/** What pressing Plot this span would download, as one sentence. */
export const planCaption = (plan: BarFetchPlan): string => {
  const sessions = formatCount(plan.session_count);
  if (!plan.is_fetch_required) return COPY_PLOT.planNothingToFetch(sessions);
  return COPY_PLOT.planFetchNeeded(
    sessions,
    formatCount(plan.missing_count),
    plan.fetch_start,
    formatCount(plan.warmup_bars),
  );
};

export const useBarFetchPlan = (span: PlotSpan, isEnabled: boolean) =>
  useQuery({
    queryKey: [QUERY_KEYS.barFetchPlan, span],
    enabled: isEnabled && isSpanComplete(span),
    queryFn: () =>
      planBarFetch({
        symbol: span.symbol,
        startDate: span.startDate,
        endDate: span.endDate,
        indicatorConfigIds: span.indicatorConfigIds,
      }),
  });

export const useIndicatorFrame = (span: PlotSpan, isEnabled: boolean) =>
  useQuery({
    queryKey: [QUERY_KEYS.indicatorFrame, span],
    enabled: isEnabled && isSpanComplete(span),
    queryFn: () =>
      previewIndicators({
        symbol: span.symbol,
        startDate: span.startDate,
        endDate: span.endDate,
        indicatorConfigIds: span.indicatorConfigIds,
      }),
  });

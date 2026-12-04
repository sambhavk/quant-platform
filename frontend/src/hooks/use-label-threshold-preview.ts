/**
 * What the label builder's buy and sell quantiles resolve to as a return over
 * the version's training period.
 *
 * A quantile is a rank, so `0.67` and `0.33` read as mirror images of each
 * other however asymmetric the distribution under them is. The resolved bars
 * are the only place that asymmetry is visible, so the panel reads them back
 * for whatever is currently typed.
 *
 * The request is deliberately hard to fire by accident: it is enabled only
 * once a version is saved and a training window is known, because resolving a
 * quantile needs stored bars and a screen must never pull bars down merely by
 * being opened. The query argument is also settled before it is keyed on, so
 * typing a quantile digit by digit asks once rather than once per keystroke.
 */
import { useEffect, useState } from 'react';
import { skipToken, useQuery } from '@tanstack/react-query';
import { LABEL_PREVIEW_DEBOUNCE_MS, LIST_STALE_TIME_MS } from '@/constants/config';
import {
  readLabelThresholdPreview,
  type LabelThresholdPreviewQuery,
} from '@/services/strategy-service';

const LABEL_PREVIEW_KEY = 'label-threshold-preview';

/**
 * The argument as it stands once typing has stopped. Held as state rather than
 * derived, because the point is for the value the query is keyed on to change
 * less often than the value the inputs hold.
 */
const useSettledQuery = (
  query: LabelThresholdPreviewQuery | null,
): LabelThresholdPreviewQuery | null => {
  const [settled, setSettled] = useState<LabelThresholdPreviewQuery | null>(query);
  const signature = query === null ? null : JSON.stringify(query);

  useEffect(() => {
    const timer = setTimeout(() => {
      setSettled(query);
    }, LABEL_PREVIEW_DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
    };
    // The signature is the whole argument, flattened: an object literal rebuilt
    // on every render would restart the timer forever.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature]);

  return settled;
};

/**
 * `null` asks nothing: `skipToken` leaves the query idle rather than running
 * it, which is what keeps an unsaved version or an unknown training window
 * from reaching the server at all.
 */
export const useLabelThresholdPreview = (query: LabelThresholdPreviewQuery | null) => {
  const settled = useSettledQuery(query);
  const askable =
    settled !== null && settled.trainingStart !== undefined && settled.trainingEnd !== undefined
      ? settled
      : null;

  return useQuery({
    queryKey: [LABEL_PREVIEW_KEY, askable],
    staleTime: LIST_STALE_TIME_MS,
    // A window with nothing stored behind it answers the same way every time,
    // so a failure is reported rather than asked again.
    retry: false,
    queryFn: askable === null ? skipToken : () => readLabelThresholdPreview(askable),
  });
};

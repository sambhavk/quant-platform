/**
 * How much of a run's window was real price history.
 *
 * `is_filled` has always been written on a carried bar and read by nobody, so
 * a run whose window the vendor only half supplied reported its Sharpe
 * exactly like one fetched in full. This is where that stops: the counts sit
 * beside the figures they qualify, and a window with carried sessions says so
 * in a warning rather than leaving the reader to subtract.
 *
 * A window with nothing stored for it renders the absent sentence, never a
 * row of zeroes - the run may well have had its bars at the time, and this
 * component must not claim to know what it ran on.
 */
import { NO_ITEMS } from '@/constants/config';
import { COPY_RUNS } from '@/constants/copy-runs';
import { formatCount } from '@/constants/formats';
import { barQualityVerdictOf } from '@/hooks/use-run-detail-view';
import type { BarQuality } from '@/types/domain';

interface BarQualityNoteProps {
  quality: BarQuality | null | undefined;
}

export const BarQualityNote = ({ quality }: BarQualityNoteProps) => {
  if (quality === null || quality === undefined) {
    return <p className="note">{COPY_RUNS.detail.barQualityUnknown}</p>;
  }
  const verdict = barQualityVerdictOf(quality);
  return (
    <>
      <dl className="readout">
        <div>
          <dt>{COPY_RUNS.detail.barQualitySessions}</dt>
          <dd>{formatCount(quality.session_count)}</dd>
        </div>
        <div>
          <dt>{COPY_RUNS.detail.barQualityStored}</dt>
          <dd>{formatCount(quality.bar_count)}</dd>
        </div>
        <div>
          <dt>{COPY_RUNS.detail.barQualityReal}</dt>
          <dd>{formatCount(quality.real_bar_count)}</dd>
        </div>
        <div>
          <dt>{COPY_RUNS.detail.barQualityCarried}</dt>
          <dd>{formatCount(quality.filled_bar_count)}</dd>
        </div>
      </dl>
      {verdict.isClean ? <p className="note">{COPY_RUNS.detail.barQualityClean}</p> : null}
      {verdict.carriedCount === NO_ITEMS ? null : (
        <p className="note warnnote">
          {COPY_RUNS.detail.barQualityCarriedNote(verdict.carriedCount, quality.session_count)}
        </p>
      )}
      {verdict.unwrittenCount === NO_ITEMS ? null : (
        <p className="note warnnote">
          {COPY_RUNS.detail.barQualityUnwrittenNote(verdict.unwrittenCount)}
        </p>
      )}
    </>
  );
};

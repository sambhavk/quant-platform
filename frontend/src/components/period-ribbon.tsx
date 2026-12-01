/**
 * The split, drawn to scale (S-12.5, S-25.2 G-4).
 *
 * The one signature element of the design: band widths are session counts, not
 * calendar lengths, so a thin training band means few sessions to fit on
 * rather than a short date range. Every number here is the server's own answer
 * from the split preview - nothing is divided in the browser.
 */
import { COPY_ML } from '@/constants/copy-ml';
import { formatCount } from '@/constants/formats';
import type { PeriodSet, PeriodWindow } from '@/types/domain';

interface PeriodRibbonProps {
  periodSet: PeriodSet;
}

/** The purge gap is a marker, not a measurement: it is drawn at a fixed width. */
const PURGE_WIDTH = '14px';

const bandStyle = (window: PeriodWindow) => ({ flex: `${String(window.session_count)} 1 0` });

export const PeriodRibbon = ({ periodSet }: PeriodRibbonProps) => (
  <div className="ribbon">
    <div className="track">
      <div className="band b-train" style={bandStyle(periodSet.training)}>
        <span>
          {COPY_ML.periods.bandLabel(
            COPY_ML.periods.trainingName,
            formatCount(periodSet.training.session_count),
          )}
        </span>
      </div>
      <div className="band b-purge" style={{ width: PURGE_WIDTH }} />
      <div className="band b-valid" style={bandStyle(periodSet.validation)}>
        <span>
          {COPY_ML.periods.bandLabel(
            COPY_ML.periods.validationName,
            formatCount(periodSet.validation.session_count),
          )}
        </span>
      </div>
      <div className="band b-purge" style={{ width: PURGE_WIDTH }} />
      <div className="band b-test" style={bandStyle(periodSet.test)}>
        <span>
          {COPY_ML.periods.bandLabel(
            COPY_ML.periods.testName,
            formatCount(periodSet.test.session_count),
          )}
        </span>
      </div>
    </div>

    <div className="scale">
      <i style={bandStyle(periodSet.training)}>{periodSet.training.start_date}</i>
      <i style={{ width: PURGE_WIDTH }} />
      <i style={bandStyle(periodSet.validation)}>{periodSet.validation.start_date}</i>
      <i style={{ width: PURGE_WIDTH }} />
      <i style={bandStyle(periodSet.test)}>{periodSet.test.start_date}</i>
    </div>

    <div className="legend">
      <span className="key">
        <i className="b-train" />
        <b>{COPY_ML.periods.trainingName}</b> {COPY_ML.periods.trainingLegend}
      </span>
      <span className="key">
        <i className="b-valid" />
        <b>{COPY_ML.periods.validationName}</b> {COPY_ML.periods.validationLegend}
      </span>
      <span className="key">
        <i className="b-test" />
        <b>{COPY_ML.periods.testName}</b> {COPY_ML.periods.testLegend}
      </span>
      <span className="key">
        <i className="b-purge" />
        <b>{COPY_ML.periods.purgeName}</b>{' '}
        {COPY_ML.periods.purgeLegend(periodSet.purge_trading_days)}
      </span>
    </div>

    <p className="note">
      {COPY_ML.periods.note(formatCount(periodSet.session_count), periodSet.symbol)}
    </p>
  </div>
);

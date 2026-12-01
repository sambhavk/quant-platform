/**
 * The Overview tab of the indicator detail screen (S-12.4).
 *
 * What the indicator reads, what it writes, and the person's own notes about
 * how to read it. The notes are part of the draft, so they are saved with the
 * version rather than edited in place.
 */
import { Panel } from './panel';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import { formatCount } from '@/constants/formats';
import type { IndicatorDraft } from '@/hooks/use-indicator-detail';
import type { IndicatorDetail } from '@/types/domain';

const INPUT_COLUMN_SEPARATOR = ', ';
const READING_NOTE_ROWS = 5;
const CAVEAT_NOTE_ROWS = 2;

interface IndicatorOverviewPaneProps {
  detail: IndicatorDetail;
  draft: IndicatorDraft;
}

export const IndicatorOverviewPane = ({ detail, draft }: IndicatorOverviewPaneProps) => (
  <>
    <dl className="readout">
      <div>
        <dt>{COPY_INDICATORS.overview.activeVersion}</dt>
        <dd>{COPY_INDICATORS.versionLabel(detail.active_config.version_number)}</dd>
      </div>
      <div>
        <dt>{COPY_INDICATORS.overview.warmup}</dt>
        <dd>
          {formatCount(detail.active_config.warmup_bars)}{' '}
          <small>{COPY_INDICATORS.overview.warmupUnit}</small>
        </dd>
      </div>
      <div>
        <dt>{COPY_INDICATORS.overview.reads}</dt>
        <dd>{detail.input_columns.join(INPUT_COLUMN_SEPARATOR)}</dd>
      </div>
      <div>
        <dt>{COPY_INDICATORS.overview.output}</dt>
        <dd>{detail.output_name}</dd>
      </div>
      <div>
        <dt>{COPY_INDICATORS.overview.plotsOn}</dt>
        <dd>
          {COPY_INDICATORS.axisLabel[detail.active_config.plot_axis] ??
            detail.active_config.plot_axis}
        </dd>
      </div>
    </dl>

    <Panel
      title={COPY_INDICATORS.overview.notesTitle}
      subtitle={COPY_INDICATORS.overview.notesSubtitle}
    >
      <div className="body stack">
        <div className="field">
          <label htmlFor="indicator-reading-note">
            {COPY_INDICATORS.overview.readingLabel}
          </label>
          <textarea
            id="indicator-reading-note"
            rows={READING_NOTE_ROWS}
            value={draft.readingNote}
            onChange={(event) => {
              draft.setReadingNote(event.target.value);
            }}
          />
        </div>
        <div className="field">
          <label htmlFor="indicator-caveat-note">{COPY_INDICATORS.overview.caveatLabel}</label>
          <textarea
            id="indicator-caveat-note"
            rows={CAVEAT_NOTE_ROWS}
            value={draft.caveatNote}
            onChange={(event) => {
              draft.setCaveatNote(event.target.value);
            }}
          />
        </div>
      </div>
    </Panel>
  </>
);

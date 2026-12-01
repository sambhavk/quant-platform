/**
 * The Parameters tab of the indicator detail screen (S-12.4, R-6).
 *
 * A configuration is immutable, so editing a parameter here is a draft of the
 * next version rather than a change to the active one. Every control starts at
 * the active version's own value, and Reset returns it there rather than to
 * the catalog default - the draft is of the next version, not of a blank one.
 */
import { Panel } from './panel';
import { ParameterControl } from './parameter-control';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import type { IndicatorDraft } from '@/hooks/use-indicator-detail';
import type { IndicatorDetail } from '@/types/domain';

interface IndicatorParametersPaneProps {
  detail: IndicatorDetail;
  draft: IndicatorDraft;
  nextVersion: number;
}

export const IndicatorParametersPane = ({
  detail,
  draft,
  nextVersion,
}: IndicatorParametersPaneProps) => (
  <Panel
    title={COPY_INDICATORS.parameters.title}
    subtitle={COPY_INDICATORS.parameters.subtitle}
  >
    <div className="body">
      <div className="row">
        {detail.parameters.map((parameter) => {
          const refusal = draft.errorFor(parameter.name);
          return (
            <ParameterControl
              key={parameter.name}
              spec={parameter}
              description={parameter.description}
              value={draft.valueFor(parameter.name)}
              isModified={draft.isModified(parameter.name)}
              {...(refusal === undefined ? {} : { error: refusal })}
              onChange={(typed) => {
                draft.setParameter(parameter.name, typed);
              }}
              resetLabel={COPY_INDICATORS.parameters.revertToSaved}
              onReset={() => {
                draft.resetParameter(parameter.name);
              }}
            />
          );
        })}
      </div>
      <div className="row">
        <div className="field grow">
          <label htmlFor="indicator-plot-axis">
            {COPY_INDICATORS.parameters.plotAxisLabel}
          </label>
          <select
            id="indicator-plot-axis"
            value={draft.plotAxis}
            onChange={(event) => {
              draft.setPlotAxis(event.target.value);
            }}
          >
            {detail.allowed_plot_axes.map((axis) => (
              <option key={axis} value={axis}>
                {COPY_INDICATORS.axisLabel[axis] ?? axis}
              </option>
            ))}
          </select>
          <span className="hint">{COPY_INDICATORS.parameters.plotAxisHint}</span>
        </div>
      </div>
      <p className="note">{COPY_INDICATORS.parameters.warmupNote}</p>
      <p className="note sealnote">{COPY_INDICATORS.parameters.sealNote(nextVersion)}</p>
      {draft.hasChanges ? null : (
        <p className="note">{COPY_INDICATORS.parameters.unchangedNote}</p>
      )}
    </div>
  </Panel>
);

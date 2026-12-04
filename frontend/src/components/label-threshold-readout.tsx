/**
 * What one label quantile resolves to as a return over the training period.
 *
 * It sits under the quantile input rather than beside it because the number it
 * prints is the same fact as the input, read back: `0.33` says nothing about
 * how far a session has to fall before it is labelled a short, and a bar of
 * -1.55% against a long bar of +4.80% is the asymmetry the quantiles hide.
 *
 * The side is picked by parameter name, because the quantile controls are
 * rendered from the label builder's catalog entry and their order in it is the
 * server's business, not this component's.
 */
import { COPY_ML } from '@/constants/copy-ml';
import { LABEL_PARAMETER_NAME } from '@/constants/config';
import { formatCount, formatPercent, formatSignedPercent } from '@/constants/formats';
import type { LabelThresholdPreview } from '@/types/domain';

interface LabelThresholdReadoutProps {
  /** Which quantile this reads back: one of `LABEL_PARAMETER_NAME`'s two. */
  parameterName: string;
  preview: LabelThresholdPreview | undefined;
  isLoading: boolean;
  /** What stands in while there is nothing to resolve against. */
  placeholder: string | null;
}

const ZERO_RETURN = 0;

interface ThresholdSide {
  threshold: number | null;
  quantileValue: number | null;
  isCostFloored: boolean;
}

const sideOf = (preview: LabelThresholdPreview, parameterName: string): ThresholdSide =>
  parameterName === LABEL_PARAMETER_NAME.buyQuantile
    ? {
        threshold: preview.buy_threshold,
        quantileValue: preview.buy_quantile_value,
        isCostFloored: preview.is_buy_cost_floored,
      }
    : {
        threshold: preview.sell_threshold,
        quantileValue: preview.sell_quantile_value,
        isCostFloored: preview.is_sell_cost_floored,
      };

const toneOf = (threshold: number): string => (threshold < ZERO_RETURN ? 'loss' : 'gain');

export const LabelThresholdReadout = ({
  parameterName,
  preview,
  isLoading,
  placeholder,
}: LabelThresholdReadoutProps) => {
  if (isLoading) {
    return <span className="hint">{COPY_ML.labels.thresholdPending}</span>;
  }
  if (preview === undefined) {
    return placeholder === null ? null : <span className="hint">{placeholder}</span>;
  }
  if (!preview.is_available) {
    return <span className="hint">{COPY_ML.labels.thresholdUnavailable}</span>;
  }

  const side = sideOf(preview, parameterName);
  if (side.threshold === null) {
    return <span className="hint">{COPY_ML.labels.thresholdUnavailable}</span>;
  }

  return (
    <>
      <span className="resolved">
        <span className="hint">{COPY_ML.labels.thresholdCaption}</span>
        <span className={`figure ${toneOf(side.threshold)}`}>
          {formatSignedPercent(side.threshold)}
        </span>
        {side.isCostFloored ? (
          <span className="chip warn" title={COPY_ML.labels.thresholdFlooredTitle}>
            {COPY_ML.labels.thresholdFlooredMark}
          </span>
        ) : null}
      </span>
      {side.isCostFloored ? (
        <span className="hint">
          {COPY_ML.labels.thresholdFlooredNote(
            formatSignedPercent(side.quantileValue),
            formatPercent(preview.cost_floor),
          )}
        </span>
      ) : (
        <span className="hint">
          {COPY_ML.labels.thresholdRowsUsed(formatCount(preview.rows_used))}
        </span>
      )}
    </>
  );
};

/**
 * The model a run of this version will use (S-12.5, S-25.2 G-5).
 *
 * One model per version, and it is not a field anywhere: it was decided once,
 * on Confirm a model, so this panel reads it back rather than offering it. The
 * artifact digest is shown because it is what ties a result to the bytes that
 * produced it.
 */
import { COPY_ML } from '@/constants/copy-ml';
import {
  formatCount,
  formatDigest,
  formatParameterMap,
  formatRatio,
} from '@/constants/formats';
import type { TrainedModel } from '@/types/domain';

interface ModelInUsePanelProps {
  model: TrainedModel;
  validationScore: number | null;
  seed: number;
}

export const ModelInUsePanel = ({ model, validationScore, seed }: ModelInUsePanelProps) => (
  <div className="panel">
    <header>
      <h2>{COPY_ML.model.title}</h2>
      <p>{COPY_ML.model.subtitle(model.fitted_on)}</p>
    </header>
    <div className="body stack">
      <div className="feat">
        <span className="nm">{model.learner_key}</span>
        <span className="k">
          {formatParameterMap(model.hyperparameters)} · {COPY_ML.model.seedLabel} {String(seed)}
        </span>
        <span className="warm">{model.selection_mode}</span>
      </div>
      <dl className="readout">
        <div>
          <dt>{COPY_ML.model.validationScore}</dt>
          <dd>{formatRatio(validationScore)}</dd>
        </div>
        <div>
          <dt>{COPY_ML.model.trainedRows}</dt>
          <dd>{formatCount(model.trained_rows)}</dd>
        </div>
        <div>
          <dt>{COPY_ML.model.artifact}</dt>
          <dd className="k">{formatDigest(model.artifact_sha256)}</dd>
        </div>
      </dl>
      <p className="hint">{COPY_ML.model.hint}</p>
    </div>
  </div>
);

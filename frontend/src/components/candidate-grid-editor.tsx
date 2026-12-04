/**
 * The values a grid search varies over, as editable lists.
 *
 * One field per hyperparameter the chosen method searches, labelled by the
 * learner family's own ParameterSpec: the names, the labels and the bounds all
 * come from the catalog, so a family that searches a fourth value is offered
 * here without a change to this file.
 *
 * The cost of the grid is printed beside it as the equation it is, because that
 * is the number the person is really editing: widening a list by two values on a
 * method that repeats five times is thirty more model fits, and a search is
 * minutes rather than seconds. One line rather than three figures - it is one
 * derived fact, and the fits are the only part of it that costs anything.
 */
import { COPY_ML } from '@/constants/copy-ml';
import { formatCount } from '@/constants/formats';
import type { CandidateGridField } from '@/hooks/use-candidate-grid';
import type { ParameterSpec } from '@/types/domain';

interface CandidateGridEditorProps {
  fields: readonly CandidateGridField[];
  specs: readonly ParameterSpec[];
  repeatCount: number;
  candidateCount: number;
  isEdited: boolean;
  onChange: (name: string, text: string) => void;
  onReset: () => void;
}

const FIELD_ID_PREFIX = 'candidate-grid-';

const boundsHint = (spec: ParameterSpec | undefined): string => {
  if (spec === undefined) return COPY_ML.grid.valuesHint;
  if (spec.minimum === null || spec.minimum === undefined) return COPY_ML.grid.valuesHint;
  if (spec.maximum === null || spec.maximum === undefined) return COPY_ML.grid.valuesHint;
  return COPY_ML.grid.boundsHint(spec.minimum, spec.maximum);
};

export const CandidateGridEditor = ({
  fields,
  specs,
  repeatCount,
  candidateCount,
  isEdited,
  onChange,
  onReset,
}: CandidateGridEditorProps) => (
  <div className="stack">
    {/* The fields and the cost of what they add up to, side by side: the box is
        as wide as the panel and the fields never filled it, so the figure the
        person is really editing sat under them in otherwise empty space. */}
    <div className="gridbox">
      <div className="row even">
        {fields.map((field) => {
          const spec = specs.find((one) => one.name === field.name);
          return (
            <div className="field" key={field.name}>
              <label htmlFor={`${FIELD_ID_PREFIX}${field.name}`}>
                {spec?.label ?? field.name}
              </label>
              <input
                id={`${FIELD_ID_PREFIX}${field.name}`}
                type="text"
                inputMode="numeric"
                value={field.text}
                aria-invalid={!field.isValid}
                aria-describedby={`${FIELD_ID_PREFIX}${field.name}-hint`}
                onChange={(event) => {
                  onChange(field.name, event.target.value);
                }}
              />
              <span className="hint" id={`${FIELD_ID_PREFIX}${field.name}-hint`}>
                {field.isValid
                  ? COPY_ML.grid.valueCount(formatCount(field.values.length), boundsHint(spec))
                  : COPY_ML.grid.invalid}
              </span>
            </div>
          );
        })}
      </div>

      <div className="cost">
        <p className="hint">
          {COPY_ML.grid.cost(formatCount(candidateCount), formatCount(repeatCount))}
        </p>
        <b className="num">{COPY_ML.grid.fits(formatCount(candidateCount * repeatCount))}</b>
        <button type="button" className="btn sm" disabled={!isEdited} onClick={onReset}>
          {COPY_ML.grid.reset}
        </button>
      </div>
    </div>
    <p className="hint">{COPY_ML.grid.note}</p>
  </div>
);

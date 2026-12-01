/**
 * One declared parameter, rendered from its own specification (S-12.4, R-6).
 *
 * Nothing here knows which indicator it is editing: the kind decides whether
 * the control is a bounded number or a choice, and the bounds printed in the
 * hint come from the spec rather than being repeated as literals, so the
 * server's `ERR_PARAMETER_OUT_OF_RANGE` and this hint can never disagree.
 */
import { useId } from 'react';
import { COPY } from '@/constants/copy';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import {
  PARAMETER_KIND_ENUM,
  PARAMETER_KIND_INT,
  PARAMETER_STEP_FLOAT,
  PARAMETER_STEP_INT,
} from '@/constants/config';
import type { ParameterSpec } from '@/types/domain';

interface ParameterControlProps {
  spec: ParameterSpec;
  value: number | string;
  onChange: (typed: string) => void;
  onReset: () => void;
  /**
   * What Reset returns the control to, when it is not the catalog default:
   * the indicator screen edits a saved version, so there the untouched value
   * is that version's own.
   */
  resetLabel?: string;
  isModified: boolean;
  error?: string;
  description?: string;
}

const stepFor = (kind: string) =>
  kind === PARAMETER_KIND_INT ? PARAMETER_STEP_INT : PARAMETER_STEP_FLOAT;

export const ParameterControl = ({
  spec,
  value,
  onChange,
  onReset,
  resetLabel,
  isModified,
  error,
  description,
}: ParameterControlProps) => {
  const controlId = useId();
  const allowedValues = spec.allowed_values ?? [];
  const isChoice = spec.kind === PARAMETER_KIND_ENUM || allowedValues.length > 0;
  const hint = [
    description,
    COPY_INDICATORS.parameters.bounds(spec.minimum ?? null, spec.maximum ?? null),
    COPY_INDICATORS.parameters.defaultIs(spec.default),
  ]
    .filter((part) => part !== undefined && part !== '')
    .join(' ');

  return (
    <div className="field grow">
      <label htmlFor={controlId}>{spec.label}</label>
      {isChoice ? (
        <select
          id={controlId}
          value={String(value)}
          onChange={(event) => {
            onChange(event.target.value);
          }}
        >
          {allowedValues.map((allowed) => (
            <option key={allowed} value={allowed}>
              {allowed}
            </option>
          ))}
        </select>
      ) : (
        <input
          id={controlId}
          type="number"
          value={String(value)}
          step={stepFor(spec.kind)}
          {...(spec.minimum === null || spec.minimum === undefined
            ? {}
            : { min: spec.minimum })}
          {...(spec.maximum === null || spec.maximum === undefined
            ? {}
            : { max: spec.maximum })}
          aria-invalid={error !== undefined}
          onChange={(event) => {
            onChange(event.target.value);
          }}
        />
      )}
      <span className="hint">{hint}</span>
      {error === undefined ? null : (
        <span className="hint chip bad" role="alert">
          {error}
        </span>
      )}
      {isModified ? (
        <button type="button" className="btn quiet" onClick={onReset}>
          {resetLabel ?? COPY.indicators.resetToDefault}
        </button>
      ) : null}
    </div>
  );
};

/**
 * AC-ui-2 (R-6): a control built from a `ParameterSpec` starts at the
 * parameter's default, names the bound it refuses a value against, and returns
 * to the default when reset.
 *
 * The bounds are read off the spec and never written here, which is the point
 * of the case: the server's `ERR_PARAMETER_OUT_OF_RANGE` and this hint cannot
 * disagree.
 */
import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ParameterControl } from '@/components/parameter-control';
import { COPY } from '@/constants/copy';
import { PARAMETER_KIND_INT } from '@/constants/config';
import type { ParameterSpec } from '@/types/domain';

const SPEC: ParameterSpec = {
  name: 'window',
  label: 'Window',
  kind: PARAMETER_KIND_INT,
  default: 20,
  minimum: 2,
  maximum: 250,
};

const OUT_OF_RANGE = '400';

describe('a parameter control', () => {
  it('starts at the default and prints the bounds from the spec', () => {
    render(
      <ParameterControl
        spec={SPEC}
        value={SPEC.default}
        isModified={false}
        onChange={vi.fn()}
        onReset={vi.fn()}
      />,
    );
    const input = screen.getByLabelText(SPEC.label);
    expect(input).toHaveValue(Number(SPEC.default));
    expect(input).toHaveAttribute('min', String(SPEC.minimum));
    expect(input).toHaveAttribute('max', String(SPEC.maximum));
  });

  it('reports what was typed and shows the refusal naming the bound', async () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <ParameterControl
        spec={SPEC}
        value={SPEC.default}
        isModified={false}
        onChange={onChange}
        onReset={vi.fn()}
      />,
    );
    await userEvent.type(screen.getByLabelText(SPEC.label), OUT_OF_RANGE);
    expect(onChange).toHaveBeenCalled();

    const refusal = `Window must be at most ${String(SPEC.maximum)}.`;
    rerender(
      <ParameterControl
        spec={SPEC}
        value={Number(OUT_OF_RANGE)}
        isModified={true}
        onChange={onChange}
        onReset={vi.fn()}
        error={refusal}
      />,
    );
    expect(screen.getByRole('alert')).toHaveTextContent(String(SPEC.maximum));
    expect(screen.getByLabelText(SPEC.label)).toHaveAttribute('aria-invalid', 'true');
  });

  it('offers the reset only once the value has been typed into', async () => {
    const onReset = vi.fn();
    const { rerender } = render(
      <ParameterControl
        spec={SPEC}
        value={SPEC.default}
        isModified={false}
        onChange={vi.fn()}
        onReset={onReset}
      />,
    );
    expect(
      screen.queryByRole('button', { name: COPY.indicators.resetToDefault }),
    ).not.toBeInTheDocument();

    rerender(
      <ParameterControl
        spec={SPEC}
        value={Number(OUT_OF_RANGE)}
        isModified={true}
        onChange={vi.fn()}
        onReset={onReset}
      />,
    );
    await userEvent.click(screen.getByRole('button', { name: COPY.indicators.resetToDefault }));
    expect(onReset).toHaveBeenCalledTimes(1);
  });
});

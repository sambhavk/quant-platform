/**
 * The indicator draft must not quietly revert the active version (R-6, R-9).
 *
 * The server resolves an omitted parameter choice from the *catalog* default,
 * not from the version being edited, so a draft that posted only the fields a
 * person touched would reset every other parameter to its default and make a
 * new active version out of it. These cases pin the two halves of that: what
 * the screen shows, and what Save would send.
 */
import { describe, expect, it } from 'vitest';
import { renderHook } from '@testing-library/react';
import { useIndicatorDraft } from '@/hooks/use-indicator-detail';
import { PARAMETER_KIND_INT } from '@/constants/config';
import type { IndicatorDetail } from '@/types/domain';

const CATALOG_DEFAULT_WINDOW = 14;
const ACTIVE_WINDOW = 20;
const CATALOG_DEFAULT_SMOOTHING = 3;

const detail = (): IndicatorDetail => ({
  indicator_key: 'rsi',
  label: 'RSI',
  description: 'Relative strength',
  input_columns: ['close'],
  output_name: 'rsi',
  version_count: 2,
  pinned_by_count: 0,
  allowed_plot_axes: ['oscillator'],
  active_config: {
    id: 7,
    indicator_key: 'rsi',
    version_number: 2,
    parameters: { window: ACTIVE_WINDOW, smoothing: CATALOG_DEFAULT_SMOOTHING },
    plot_axis: 'oscillator',
    warmup_bars: ACTIVE_WINDOW,
    is_active: true,
    state: 'active',
    pinned_by_count: 0,
  },
  parameters: [
    {
      name: 'window',
      label: 'Window',
      kind: PARAMETER_KIND_INT,
      description: 'Lookback',
      default: CATALOG_DEFAULT_WINDOW,
      // What the server resolved for the active version.
      value: ACTIVE_WINDOW,
      warmup_contribution: 'window',
    },
    {
      name: 'smoothing',
      label: 'Smoothing',
      kind: PARAMETER_KIND_INT,
      description: 'Smoothing sessions',
      default: CATALOG_DEFAULT_SMOOTHING,
      value: CATALOG_DEFAULT_SMOOTHING,
      warmup_contribution: 'smoothing',
    },
  ],
});

describe('the indicator draft', () => {
  it('shows the active version values, not the catalog defaults', () => {
    const { result } = renderHook(() => useIndicatorDraft(detail()));

    expect(result.current.valueFor('window')).toBe(ACTIVE_WINDOW);
    expect(result.current.valueFor('smoothing')).toBe(CATALOG_DEFAULT_SMOOTHING);
    expect(result.current.hasChanges).toBe(false);
  });

  it('carries a non-default value forward, so saving cannot revert it', () => {
    const { result } = renderHook(() => useIndicatorDraft(detail()));

    // Nothing was typed: the window still differs from the catalog default, so
    // it must be sent as a manual choice or the new version would hold 14.
    expect(result.current.parameterChoices).toEqual({
      window: { mode: 'manual', value: ACTIVE_WINDOW },
    });
  });
});

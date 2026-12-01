/**
 * What the curves say about the session under the crosshair (S-12).
 *
 * The same affordance the ticker plot has, built the same way: the figures
 * are read out of the series the chart was given, by index, so the readout is
 * as right as the data and not as right as the chart's bookkeeping.
 *
 * With nothing hovered the last session is read instead of nothing, so the
 * figures are there to be compared against before the pointer arrives.
 */
import { useMemo } from 'react';
import { COPY_PLOT } from '@/constants/copy-plot';
import { MISSING_VALUE } from '@/constants/formats';
import type { ChartAxis, ChartSeries, PaneReadout, ReadoutValue } from '@/types/chart';

const SINGLE_PANE_INDEX = 0;
const LAST_OFFSET = 1;

export type CurveValueFormat = (value: number) => string;

const indexRead = (axisLabels: readonly string[], hoveredIndex: number | null): number =>
  hoveredIndex ?? axisLabels.length - LAST_OFFSET;

const valueOf = (
  series: ChartSeries,
  index: number,
  format: Record<ChartAxis, CurveValueFormat>,
): string => {
  const value = series.values[index];
  if (value === null || value === undefined || !Number.isFinite(value)) return MISSING_VALUE;
  return format[series.axis](value);
};

export const curveReadoutOf = (
  series: readonly ChartSeries[],
  axisLabels: readonly string[],
  hoveredIndex: number | null,
  format: Record<ChartAxis, CurveValueFormat>,
): PaneReadout | null => {
  const index = indexRead(axisLabels, hoveredIndex);
  const label = axisLabels[index];
  if (label === undefined) return null;
  const values: readonly ReadoutValue[] = series.map((one) => ({
    key: one.key,
    label: one.label,
    value: valueOf(one, index, format),
    colour: one.colour,
  }));
  return { paneIndex: SINGLE_PANE_INDEX, title: `${COPY_PLOT.sessionColumn} ${label}`, values };
};

export const useCurveReadout = (
  series: readonly ChartSeries[],
  axisLabels: readonly string[],
  hoveredIndex: number | null,
  format: Record<ChartAxis, CurveValueFormat>,
): PaneReadout | null =>
  useMemo(
    () => curveReadoutOf(series, axisLabels, hoveredIndex, format),
    [series, axisLabels, hoveredIndex, format],
  );

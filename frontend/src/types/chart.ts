/**
 * What a chart is given to draw (S-12).
 *
 * The shape lives in `types/` rather than in the chart component, because the
 * hooks that build a series must not reach into `components/` to name what
 * they are building.
 */
export type ChartAxis = 'left' | 'right';

export interface ChartSeries {
  key: string;
  label: string;
  colour: string;
  axis: ChartAxis;
  values: readonly (number | null)[];
  dashed?: boolean;
}

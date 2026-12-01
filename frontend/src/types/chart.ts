/**
 * What a chart is given to draw (S-12).
 *
 * The shape lives in `types/` rather than in the chart component, because the
 * hooks that build a series must not reach into `components/` to name what
 * they are building.
 *
 * Two shapes, for two charts. `ChartSeries` is the overlaid SVG chart an
 * equity curve is drawn with. `PlotModel` is the stacked ticker plot: price
 * and volume in one pane, and every oscillator in a pane of its own, because
 * a price in rupees and an index between zero and a hundred cannot share a
 * scale and reading them against each other is the whole point of the screen.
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

/** A session's open, high, low and close, at the date the chart plots it on. */
export interface CandlePoint {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

/**
 * A session's volume. Whether it rose is carried rather than a colour: the
 * colours come from the document's own custom properties, which only the
 * chart can resolve.
 */
export interface VolumePoint {
  time: string;
  value: number;
  isRising: boolean;
}

export interface PlotLinePoint {
  time: string;
  value: number;
}

/** One indicator curve, named by the custom property that colours it. */
export interface PlotLine {
  key: string;
  label: string;
  colourVariable: string;
  points: readonly PlotLinePoint[];
}

/** One stacked pane under the price: a single oscillator and its scale. */
export interface PlotPane {
  key: string;
  title: string;
  line: PlotLine;
}

export interface PlotModel {
  candles: readonly CandlePoint[];
  volume: readonly VolumePoint[];
  priceLines: readonly PlotLine[];
  oscillatorPanes: readonly PlotPane[];
}

/** One figure in a pane's hover readout: `C 2,254.30`, `RSI 14 58.67`. */
export interface ReadoutValue {
  key: string;
  label: string;
  value: string;
  colour?: string;
}

/** What one pane says about the session under the crosshair. */
export interface PaneReadout {
  paneIndex: number;
  title: string;
  values: readonly ReadoutValue[];
}

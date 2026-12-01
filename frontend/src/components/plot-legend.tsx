/**
 * The key beside a chart (S-12).
 *
 * Every chart on the platform is the same `LineChart`, so its legend is the
 * same element too: one swatch in the series' own colour, the series' label,
 * and - only where the chart has two scales - which axis the line is read
 * against. Three screens drew this by hand before, which is three chances for
 * a swatch to stop matching the line it names.
 */
import type { ChartSeries } from '@/types/chart';

interface AxisLabels {
  left: string;
  right: string;
}

interface PlotLegendProps {
  series: readonly ChartSeries[];
  /** Given only by a two-axis chart, where the scale is part of the reading. */
  axisLabels?: AxisLabels;
}

const LEFT_AXIS = 'left';

export const PlotLegend = ({ series, axisLabels }: PlotLegendProps) => (
  <div className="plotlegend">
    {series.map((one) => (
      <span key={one.key}>
        <i style={{ background: one.colour }} />
        {one.label}
        {axisLabels === undefined ? null : (
          <b className="axis">{one.axis === LEFT_AXIS ? axisLabels.left : axisLabels.right}</b>
        )}
      </span>
    ))}
  </div>
);

/**
 * The one chart every series on the platform is drawn with (S-12).
 *
 * Inline SVG rather than a charting library: the locked design draws its own
 * axes and the accessibility rules are specific - `role="img"` with a sentence
 * that states the series and its range, and a visually-hidden data table
 * beside it so the content is never chart-only.
 *
 * A series names the axis it belongs to. Two axes rather than one, because a
 * price in rupees and an oscillator between zero and a hundred cannot share a
 * scale and the design reads them together on one pane.
 *
 * It reads under the pointer the way the ticker plot does: a vertical line on
 * the session under the cursor, a dot where each curve crosses it, and the
 * figures for that session written over the pane. Four curves an eye has to
 * follow across twelve hundred sessions are not read off the shapes alone.
 */
import { useMemo } from 'react';
import { PaneReadoutRow } from './pane-readout';
import { formatRatio } from '@/constants/formats';
import { useChartCrosshair } from '@/hooks/use-chart-crosshair';
import { useCurveReadout, type CurveValueFormat } from '@/hooks/use-curve-readout';
import type { ChartAxis, ChartSeries } from '@/types/chart';

const VIEW_WIDTH = 820;
const VIEW_HEIGHT = 288;
const PLOT_LEFT = 64;
const PLOT_RIGHT = 756;
const PLOT_TOP = 24;
const PLOT_BOTTOM = 258;
const LABEL_BASELINE = 272;
const GRID_LINES = 4;
const AXIS_LABEL_GAP = 6;
const RIGHT_LABEL_GAP = 6;
const SINGLE_POINT = 1;
const MAX_X_LABELS = 4;
const CROSSHAIR_DOT_RADIUS = 3;
/** A label within half a step of the last one would overlap it. */
const LABEL_CLEARANCE = 2;

interface LineChartProps {
  dates: readonly string[];
  series: readonly ChartSeries[];
  ariaLabel: string;
  leftAxisLabel: string;
  rightAxisLabel?: string;
  /**
   * How the readout writes a figure, per axis: a portfolio value is cash and
   * an indexed curve or a drawdown is a ratio, and printing one as the other
   * is how a readout starts lying about its own units.
   */
  formatLeftValue?: CurveValueFormat;
  formatRightValue?: CurveValueFormat;
}

interface Extent {
  low: number;
  high: number;
}

const extentOf = (series: readonly ChartSeries[], axis: ChartAxis): Extent | null => {
  const values = series
    .filter((one) => one.axis === axis)
    .flatMap((one) => one.values)
    .filter((value): value is number => value !== null && Number.isFinite(value));
  if (values.length === 0) return null;
  const low = Math.min(...values);
  const high = Math.max(...values);
  return low === high ? { low: low - SINGLE_POINT, high: high + SINGLE_POINT } : { low, high };
};

const xAt = (index: number, count: number): number => {
  if (count <= SINGLE_POINT) return PLOT_LEFT;
  return PLOT_LEFT + ((PLOT_RIGHT - PLOT_LEFT) * index) / (count - SINGLE_POINT);
};

const yAt = (value: number, extent: Extent): number => {
  const span = extent.high - extent.low;
  const fraction = span === 0 ? 0 : (value - extent.low) / span;
  return PLOT_BOTTOM - fraction * (PLOT_BOTTOM - PLOT_TOP);
};

const pathOf = (series: ChartSeries, extent: Extent, count: number): string =>
  series.values
    .map((value, index) =>
      value === null || !Number.isFinite(value)
        ? null
        : `${xAt(index, count).toFixed(1)} ${yAt(value, extent).toFixed(1)}`,
    )
    .reduce<string[]>((parts, point) => {
      if (point === null) return parts;
      parts.push(`${parts.length === 0 ? 'M' : 'L'}${point}`);
      return parts;
    }, [])
    .join(' ');

const ticksOf = (extent: Extent): number[] =>
  Array.from(
    { length: GRID_LINES },
    (_unused, index) => extent.low + ((extent.high - extent.low) * (index + 1)) / GRID_LINES,
  );

/**
 * The sessions that get a label. The last one is always labelled, and a label
 * that would land on top of it is dropped rather than drawn over it: two
 * overlapping numbers at the right edge read as one wrong number.
 */
const xLabelIndexes = (count: number): number[] => {
  if (count === 0) return [];
  const step = Math.max(1, Math.floor((count - SINGLE_POINT) / (MAX_X_LABELS - SINGLE_POINT)));
  const last = count - SINGLE_POINT;
  const indexes: number[] = [];
  for (let index = 0; index < count; index += step) {
    if (last - index >= step / LABEL_CLEARANCE) indexes.push(index);
  }
  indexes.push(last);
  return indexes;
};

export const LineChart = ({
  dates,
  series,
  ariaLabel,
  leftAxisLabel,
  rightAxisLabel,
  formatLeftValue = formatRatio,
  formatRightValue = formatRatio,
}: LineChartProps) => {
  const count = dates.length;
  const left = extentOf(series, 'left');
  const right = extentOf(series, 'right');
  const crosshair = useChartCrosshair(count);
  const format = useMemo(
    () => ({ left: formatLeftValue, right: formatRightValue }),
    [formatLeftValue, formatRightValue],
  );
  const readout = useCurveReadout(series, dates, crosshair.hoveredIndex, format);
  const hoveredX = crosshair.hoveredIndex === null ? null : xAt(crosshair.hoveredIndex, count);

  return (
    <div className="chartbox">
      {readout === null ? null : <PaneReadoutRow readout={readout} />}
      <svg
        className="chart"
        viewBox={`0 0 ${String(VIEW_WIDTH)} ${String(VIEW_HEIGHT)}`}
        role="img"
        aria-label={ariaLabel}
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          if (box.width === 0) return;
          const viewX = ((event.clientX - box.left) / box.width) * VIEW_WIDTH;
          crosshair.follow((viewX - PLOT_LEFT) / (PLOT_RIGHT - PLOT_LEFT));
        }}
        onPointerLeave={crosshair.clear}
      >
        {left === null
          ? null
          : ticksOf(left).map((tick) => (
              <g key={`left-${String(tick)}`}>
                <line
                  className="grid"
                  x1={PLOT_LEFT}
                  y1={yAt(tick, left)}
                  x2={PLOT_RIGHT}
                  y2={yAt(tick, left)}
                />
                <text
                  x={PLOT_LEFT - AXIS_LABEL_GAP}
                  y={yAt(tick, left) + AXIS_LABEL_GAP / 2}
                  textAnchor="end"
                >
                  {tick.toFixed(tick >= 100 ? 0 : 2)}
                </text>
              </g>
            ))}
        <line
          className="axis"
          x1={PLOT_LEFT}
          y1={PLOT_BOTTOM}
          x2={PLOT_RIGHT}
          y2={PLOT_BOTTOM}
        />
        <line className="axis" x1={PLOT_LEFT} y1={PLOT_TOP} x2={PLOT_LEFT} y2={PLOT_BOTTOM} />
        {right === null ? null : (
          <>
            <line
              className="axis"
              x1={PLOT_RIGHT}
              y1={PLOT_TOP}
              x2={PLOT_RIGHT}
              y2={PLOT_BOTTOM}
            />
            {ticksOf(right).map((tick) => (
              <text
                key={`right-${String(tick)}`}
                className="rlab"
                x={PLOT_RIGHT + RIGHT_LABEL_GAP}
                y={yAt(tick, right) + AXIS_LABEL_GAP / 2}
              >
                {tick.toFixed(tick >= 100 ? 0 : 1)}
              </text>
            ))}
          </>
        )}
        {series.map((one) => {
          const extent = one.axis === 'left' ? left : right;
          if (extent === null) return null;
          return (
            <path
              key={one.key}
              className={one.axis === 'left' ? 'px' : 'osc'}
              style={{
                stroke: one.colour,
                ...(one.dashed === true ? { strokeDasharray: '4 3' } : {}),
              }}
              d={pathOf(one, extent, count)}
            />
          );
        })}
        {hoveredX === null || crosshair.hoveredIndex === null ? null : (
          <g className="cross">
            <line x1={hoveredX} y1={PLOT_TOP} x2={hoveredX} y2={PLOT_BOTTOM} />
            {series.map((one) => {
              const extent = one.axis === 'left' ? left : right;
              const value = one.values[crosshair.hoveredIndex ?? 0];
              if (extent === null || value === null || value === undefined) return null;
              if (!Number.isFinite(value)) return null;
              return (
                <circle
                  key={one.key}
                  className="dot"
                  cx={hoveredX}
                  cy={yAt(value, extent)}
                  r={CROSSHAIR_DOT_RADIUS}
                  style={{ fill: one.colour }}
                />
              );
            })}
          </g>
        )}
        {xLabelIndexes(count).map((index) => (
          <text
            key={dates[index] ?? String(index)}
            x={xAt(index, count)}
            y={LABEL_BASELINE}
            textAnchor={index === count - SINGLE_POINT ? 'end' : 'start'}
          >
            {dates[index]}
          </text>
        ))}
      </svg>
      <table className="visually-hidden">
        <caption>{ariaLabel}</caption>
        <thead>
          <tr>
            <th>Session</th>
            {series.map((one) => (
              <th key={one.key}>
                {one.label} (
                {one.axis === 'left' ? leftAxisLabel : (rightAxisLabel ?? one.axis)})
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {dates.map((date, index) => (
            <tr key={date}>
              <th scope="row">{date}</th>
              {series.map((one) => (
                <td key={one.key}>{one.values[index] ?? ''}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

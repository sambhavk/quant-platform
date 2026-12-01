/**
 * The ticker plot's figures as a table, for readers who are not looking at it
 * (S-12).
 *
 * No plot on this platform is chart-only, and a canvas has nothing a screen
 * reader can walk. The table is built once per model rather than per hover:
 * it is memoised, because the crosshair moves constantly and nothing in here
 * depends on where it is.
 */
import { memo } from 'react';
import { COPY_PLOT } from '@/constants/copy-plot';
import { MISSING_VALUE } from '@/constants/formats';
import type { PlotLine, PlotModel } from '@/types/chart';

interface PlotDataTableProps {
  model: PlotModel;
  caption: string;
}

const linesOf = (model: PlotModel): readonly PlotLine[] => [
  ...model.priceLines,
  ...model.oscillatorPanes.map((pane) => pane.line),
];

const valueByDate = (line: PlotLine): ReadonlyMap<string, number> =>
  new Map(line.points.map((point) => [point.time, point.value]));

export const PlotDataTable = memo(({ model, caption }: PlotDataTableProps) => {
  const lines = linesOf(model);
  const values = lines.map(valueByDate);
  const volumeByDate = new Map(model.volume.map((point) => [point.time, point.value]));
  return (
    <table className="visually-hidden">
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th>{COPY_PLOT.sessionColumn}</th>
          <th>{COPY_PLOT.readout.open}</th>
          <th>{COPY_PLOT.readout.high}</th>
          <th>{COPY_PLOT.readout.low}</th>
          <th>{COPY_PLOT.readout.close}</th>
          <th>{COPY_PLOT.volumeTitle}</th>
          {lines.map((line) => (
            <th key={line.key}>{line.label}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {model.candles.map((candle) => (
          <tr key={candle.time}>
            <th scope="row">{candle.time}</th>
            <td>{candle.open}</td>
            <td>{candle.high}</td>
            <td>{candle.low}</td>
            <td>{candle.close}</td>
            <td>{volumeByDate.get(candle.time) ?? MISSING_VALUE}</td>
            {lines.map((line, index) => (
              <td key={line.key}>{values[index]?.get(candle.time) ?? MISSING_VALUE}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
});

PlotDataTable.displayName = 'PlotDataTable';

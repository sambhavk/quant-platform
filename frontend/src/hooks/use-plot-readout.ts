/**
 * What each pane says about the session under the crosshair (S-12.1).
 *
 * The figures are read out of the plot model by date, not out of the chart.
 * The library would hand back the points it is holding, but then the readout
 * would only be as right as the chart's own bookkeeping, and it could not be
 * tested without a canvas. A date is enough: it is what the crosshair reports
 * and what every pane indexes on.
 *
 * With nothing hovered the last session is read instead of nothing, so the
 * figures are there to be compared against before the pointer arrives.
 */
import { useMemo } from 'react';
import { COPY_PLOT } from '@/constants/copy-plot';
import { formatCount, formatMoney, formatRatio } from '@/constants/formats';
import { cssVariable } from '@/constants/plot';
import type { PaneReadout, PlotModel, ReadoutValue } from '@/types/chart';

const PRICE_PANE_INDEX = 0;
const FIRST_OSCILLATOR_PANE_INDEX = 1;
const LAST_POINT = -1;

const valueAt = <TPoint extends { time: string }>(
  points: readonly TPoint[],
  date: string | null,
): TPoint | undefined =>
  date === null ? points.at(LAST_POINT) : points.find((point) => point.time === date);

const priceValues = (model: PlotModel, date: string | null): readonly ReadoutValue[] => {
  const candle = valueAt(model.candles, date);
  if (candle === undefined) return [];
  const volume = valueAt(model.volume, date);
  const prices: ReadoutValue[] = [
    {
      key: COPY_PLOT.readout.open,
      label: COPY_PLOT.readout.open,
      value: formatMoney(candle.open),
    },
    {
      key: COPY_PLOT.readout.high,
      label: COPY_PLOT.readout.high,
      value: formatMoney(candle.high),
    },
    {
      key: COPY_PLOT.readout.low,
      label: COPY_PLOT.readout.low,
      value: formatMoney(candle.low),
    },
    {
      key: COPY_PLOT.readout.close,
      label: COPY_PLOT.readout.close,
      value: formatMoney(candle.close),
    },
  ];
  if (volume !== undefined) {
    prices.push({
      key: COPY_PLOT.readout.volume,
      label: COPY_PLOT.readout.volume,
      value: formatCount(volume.value),
    });
  }
  model.priceLines.forEach((line) => {
    const point = valueAt(line.points, date);
    prices.push({
      key: line.key,
      label: line.label,
      value: formatMoney(point?.value),
      colour: cssVariable(line.colourVariable),
    });
  });
  return prices;
};

export const readoutsOf = (
  model: PlotModel,
  priceTitle: string,
  date: string | null,
): readonly PaneReadout[] => {
  const price: PaneReadout = {
    paneIndex: PRICE_PANE_INDEX,
    title: priceTitle,
    values: priceValues(model, date),
  };
  const oscillators = model.oscillatorPanes.map((pane, index) => ({
    paneIndex: FIRST_OSCILLATOR_PANE_INDEX + index,
    title: pane.title,
    values: [
      {
        key: pane.line.key,
        label: '',
        value: formatRatio(valueAt(pane.line.points, date)?.value),
        colour: cssVariable(pane.line.colourVariable),
      },
    ],
  }));
  return [price, ...oscillators];
};

export const usePlotReadouts = (
  model: PlotModel,
  priceTitle: string,
  date: string | null,
): readonly PaneReadout[] =>
  useMemo(() => readoutsOf(model, priceTitle, date), [model, priceTitle, date]);

/**
 * The ticker plot: candles, volume and one pane per oscillator (S-12.1).
 *
 * This is the one place on the platform that uses a charting library rather
 * than the design's own inline SVG. An equity curve is a line and the SVG
 * chart draws it well; a price plot is candles, a volume histogram, stacked
 * panes that share a time scale, a magnet crosshair and a readout per pane,
 * and all of that is Lightweight Charts' subject rather than ours.
 *
 * The canvas costs the SVG chart's two accessibility affordances, so both are
 * rebuilt here: the container carries `role="img"` and a sentence, and the
 * same figures follow in a visually-hidden table, because no plot on this
 * platform is allowed to be chart-only.
 *
 * The chart is rebuilt whenever the model or the colour scheme changes rather
 * than diffed into place. A model only changes when a person presses Plot
 * this span, so the cost is paid exactly when they already expect a redraw.
 */
import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  CandlestickSeries,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  createChart,
  type IChartApi,
  type IPaneApi,
  type MouseEventParams,
  type Time,
} from 'lightweight-charts';
import { PaneReadoutRow } from './pane-readout';
import { PlotDataTable } from './plot-data-table';
import { useChartPalette, type ChartPalette } from '@/hooks/use-chart-palette';
import { usePlotReadouts } from '@/hooks/use-plot-readout';
import type { PlotModel } from '@/types/chart';

const PRICE_PANE_INDEX = 0;
const PRICE_PANE_STRETCH = 3;
const OSCILLATOR_PANE_STRETCH = 1;
const PRICE_PANE_HEIGHT = 320;
const OSCILLATOR_PANE_HEIGHT = 120;
const VOLUME_SCALE_ID = 'volume';
const VOLUME_TOP_MARGIN = 0.82;
const VOLUME_BOTTOM_MARGIN = 0;
const PRICE_TOP_MARGIN = 0.08;
const PRICE_BOTTOM_MARGIN = 0.26;
const LINE_WIDTH = 2;
const VOLUME_OPACITY = 0.45;
const PRICE_DECIMALS = 2;
const MINIMUM_MOVE = 0.01;
const HEX_ALPHA_SCALE = 255;
const HEX = 16;

/**
 * Volume is a backdrop to the candles above it, so it is drawn at under half
 * strength in the same two colours rather than in a third one that would read
 * as a separate thing. The canvas is what turns the stylesheet's colour -
 * which may be a name, an `rgb()` or a hex - into a hex an alpha can be
 * appended to.
 */
const washed = (colour: string): string => {
  const context = document.createElement('canvas').getContext('2d');
  if (context === null) return colour;
  context.fillStyle = colour;
  const alpha = Math.round(VOLUME_OPACITY * HEX_ALPHA_SCALE).toString(HEX);
  return `${context.fillStyle}${alpha}`;
};

const chartOptions = (palette: ChartPalette) => ({
  autoSize: true,
  layout: {
    background: { color: palette.background },
    textColor: palette.text,
    panes: { separatorColor: palette.border, separatorHoverColor: palette.grid },
  },
  grid: {
    vertLines: { color: palette.grid },
    horzLines: { color: palette.grid },
  },
  rightPriceScale: { borderColor: palette.border },
  timeScale: { borderColor: palette.border },
  crosshair: { mode: CrosshairMode.Normal },
});

const drawPrice = (chart: IChartApi, model: PlotModel, palette: ChartPalette): void => {
  const candles = chart.addSeries(
    CandlestickSeries,
    {
      upColor: palette.rising,
      downColor: palette.falling,
      borderUpColor: palette.rising,
      borderDownColor: palette.falling,
      wickUpColor: palette.rising,
      wickDownColor: palette.falling,
      priceFormat: { type: 'price', precision: PRICE_DECIMALS, minMove: MINIMUM_MOVE },
    },
    PRICE_PANE_INDEX,
  );
  candles.setData([...model.candles]);
  candles.priceScale().applyOptions({
    scaleMargins: { top: PRICE_TOP_MARGIN, bottom: PRICE_BOTTOM_MARGIN },
  });

  const volume = chart.addSeries(
    HistogramSeries,
    { priceScaleId: VOLUME_SCALE_ID, priceFormat: { type: 'volume' } },
    PRICE_PANE_INDEX,
  );
  const rising = washed(palette.rising);
  const falling = washed(palette.falling);
  volume.setData(
    model.volume.map((point) => ({
      time: point.time,
      value: point.value,
      color: point.isRising ? rising : falling,
    })),
  );
  volume.priceScale().applyOptions({
    scaleMargins: { top: VOLUME_TOP_MARGIN, bottom: VOLUME_BOTTOM_MARGIN },
  });

  model.priceLines.forEach((line) => {
    const series = chart.addSeries(
      LineSeries,
      {
        color: palette.resolve(line.colourVariable),
        lineWidth: LINE_WIDTH,
        priceLineVisible: false,
        lastValueVisible: false,
      },
      PRICE_PANE_INDEX,
    );
    series.setData([...line.points]);
  });
};

/**
 * Each oscillator gets its pane asked for explicitly rather than conjured by
 * passing a pane index the chart does not have yet: `addPane` hands the pane
 * back, so its height and the element the readout mounts in are known here
 * and now, where adding a series to a future index leaves `panes()` reporting
 * only the one that already existed.
 */
const drawOscillators = (
  chart: IChartApi,
  model: PlotModel,
  palette: ChartPalette,
): readonly IPaneApi<Time>[] =>
  model.oscillatorPanes.map((oscillator) => {
    const pane = chart.addPane();
    const series = pane.addSeries(LineSeries, {
      color: palette.resolve(oscillator.line.colourVariable),
      lineWidth: LINE_WIDTH,
      priceLineVisible: false,
      priceFormat: { type: 'price', precision: PRICE_DECIMALS, minMove: MINIMUM_MOVE },
    });
    series.setData([...oscillator.line.points]);
    pane.setStretchFactor(OSCILLATOR_PANE_STRETCH);
    return pane;
  });

/**
 * Where a pane's readout is mounted. The library lays its panes out as table
 * rows, and a pane's own element is the row: a `div` dropped straight into it
 * is invalid HTML, which React says so about. The cell that holds the pane's
 * canvases is the one that is positioned, so it is both valid and the right
 * box for an absolute readout to sit in.
 */
const readoutHostOf = (pane: HTMLElement): HTMLElement =>
  [...pane.children].find(
    (cell): cell is HTMLElement =>
      cell instanceof HTMLElement && cell.querySelector('canvas') !== null,
  ) ?? pane;

/** Tall enough that the price keeps its shape as panes are added under it. */
export const chartHeightFor = (oscillatorCount: number): number =>
  PRICE_PANE_HEIGHT + OSCILLATOR_PANE_HEIGHT * oscillatorCount;

interface CandleChartProps {
  model: PlotModel;
  priceTitle: string;
  ariaLabel: string;
}

export const CandleChart = ({ model, priceTitle, ariaLabel }: CandleChartProps) => {
  const palette = useChartPalette();
  const container = useRef<HTMLDivElement>(null);
  const [paneElements, setPaneElements] = useState<readonly HTMLElement[]>([]);
  const [hoveredDate, setHoveredDate] = useState<string | null>(null);
  const readouts = usePlotReadouts(model, priceTitle, hoveredDate);

  useEffect(() => {
    const element = container.current;
    if (element === null) return undefined;
    const chart = createChart(element, chartOptions(palette));
    drawPrice(chart, model, palette);
    const pricePane = chart.panes()[PRICE_PANE_INDEX];
    pricePane?.setStretchFactor(PRICE_PANE_STRETCH);
    const panes = [
      ...(pricePane === undefined ? [] : [pricePane]),
      ...drawOscillators(chart, model, palette),
    ];
    chart.timeScale().fitContent();

    const followCrosshair = (param: MouseEventParams) => {
      setHoveredDate(typeof param.time === 'string' ? param.time : null);
    };
    chart.subscribeCrosshairMove(followCrosshair);
    /**
     * A pane that was added this tick has no element yet, so the readouts are
     * mounted on the next frame, once the chart has laid itself out.
     */
    const frame = requestAnimationFrame(() => {
      setPaneElements(
        panes
          .map((pane) => pane.getHTMLElement())
          .filter((pane): pane is HTMLElement => pane !== null)
          .map(readoutHostOf),
      );
    });

    return () => {
      cancelAnimationFrame(frame);
      chart.unsubscribeCrosshairMove(followCrosshair);
      chart.remove();
      setPaneElements([]);
    };
  }, [model, palette]);

  return (
    <>
      <div
        className="candlechart"
        ref={container}
        role="img"
        aria-label={ariaLabel}
        style={{ height: chartHeightFor(model.oscillatorPanes.length) }}
      />
      {paneElements.map((pane, index) => {
        const readout = readouts[index];
        if (readout === undefined) return null;
        return createPortal(
          <PaneReadoutRow readout={readout} />,
          pane,
          String(readout.paneIndex),
        );
      })}
      <PlotDataTable model={model} caption={ariaLabel} />
    </>
  );
};

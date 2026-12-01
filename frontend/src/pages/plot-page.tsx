/**
 * Ticker plot (s-plot, S-12.1, S-25.2 G-1 and G-2).
 *
 * Stacked panes that share one time scale: candles and volume on top, every
 * oscillator in a pane of its own, and a crosshair that reads all of them at
 * the same session. Every layer draws the configuration the registry holds as
 * active, and the caption says what pressing Plot this span would download -
 * the plan is read before anything is fetched, so the cost is visible before
 * it is paid.
 *
 * The plan is only asked for once the span is complete and ordered, because a
 * half-typed or reversed span is a refusal the server would have to make.
 *
 * The body is keyed on the ticker, so arriving at `?symbol=` for another one
 * starts it from nothing: a drawn span belongs to the ticker it was drawn for,
 * and keeping it would put one ticker's indicators on another's prices.
 */
import { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AsyncSection } from '@/components/async-section';
import { CandleChart } from '@/components/candle-chart';
import { EmptyState } from '@/components/empty-state';
import { Panel } from '@/components/panel';
import { ScreenHead } from '@/components/screen-head';
import { COPY } from '@/constants/copy';
import { COPY_PLOT } from '@/constants/copy-plot';
import { MISSING_VALUE, formatCount } from '@/constants/formats';
import { NO_ITEMS } from '@/constants/config';
import { PLOT_AXIS_PRICE } from '@/constants/plot';
import { ROUTES } from '@/constants/routes';
import { useBars } from '@/hooks/use-bars';
import { useIndicators } from '@/hooks/use-indicators';
import { usePlotModel } from '@/hooks/use-plot-model';
import {
  isSpanComplete,
  isoDaysAgo,
  planCaption,
  todayIso,
  useBarFetchPlan,
  useIndicatorFrame,
  type PlotSpan,
} from '@/hooks/use-plot-span';
import { barsCsvUrl } from '@/services/market-data-service';
import type { BarFetchPlan, IndicatorRegistryEntry, Page } from '@/types/domain';

const SYMBOL_PARAM = 'symbol';
const DEFAULT_SPAN_DAYS = 365;

interface PlotBodyProps {
  symbol: string;
}

const PlotBody = ({ symbol }: PlotBodyProps) => {
  const [startDate, setStartDate] = useState(() => isoDaysAgo(DEFAULT_SPAN_DAYS));
  const [endDate, setEndDate] = useState(todayIso);
  const [drawn, setDrawn] = useState<PlotSpan | null>(null);
  const [selected, setSelected] = useState<readonly number[]>([]);
  const indicators = useIndicators();

  const pending: PlotSpan = useMemo(
    () => ({ symbol, startDate, endDate, indicatorConfigIds: [...selected] }),
    [symbol, startDate, endDate, selected],
  );
  const isPlanReadable = isSpanComplete(pending);
  const plan = useBarFetchPlan(pending, isPlanReadable);
  const bars = useBars(
    { symbol, startDate: drawn?.startDate ?? startDate, endDate: drawn?.endDate ?? endDate },
    drawn !== null,
  );
  /**
   * Ticking a layer draws it at once. What the button pinned was the pair of
   * dates, not the layer list, so the frame is read for the drawn span's dates
   * and whatever is ticked now: a half-typed date still cannot reach the
   * server, and a tick no longer has to wait for a press to be honoured.
   *
   * A plot with no layers ticked asks for no frame. The flag is held here
   * rather than read back off the query, because a disabled query reports
   * itself as pending forever: waiting on it would leave the chart loading
   * for a span whose bars had already arrived.
   */
  const framed: PlotSpan | null = useMemo(
    () => (drawn === null ? null : { ...drawn, indicatorConfigIds: [...selected] }),
    [drawn, selected],
  );
  const isFrameWanted = framed !== null && framed.indicatorConfigIds.length > NO_ITEMS;
  const frame = useIndicatorFrame(framed ?? pending, isFrameWanted);

  const layers: readonly IndicatorRegistryEntry[] = indicators.data?.items ?? [];
  const plot = usePlotModel(bars.data, frame.data, layers);
  const indicatorCount = formatCount(plot.indicatorCount);

  const toggle = (configId: number) => {
    setSelected((current) =>
      current.includes(configId)
        ? current.filter((one) => one !== configId)
        : [...current, configId],
    );
  };

  /** The chart waits for both reads, so a layer never appears a beat late. */
  const redraw = () => {
    void bars.refetch();
    if (frame.isFetched) void frame.refetch();
  };

  return (
    <section className="screen">
      <p className="crumb">{`${COPY.shell.tickers} / ${symbol}`}</p>
      <ScreenHead
        title={COPY_PLOT.headTitle(symbol)}
        lead={COPY.plot.title}
        actions={
          drawn === null ? null : (
            <a
              className="btn"
              href={barsCsvUrl({ symbol, startDate: drawn.startDate, endDate: drawn.endDate })}
            >
              {COPY_PLOT.exportBars}
            </a>
          )
        }
      />

      <form
        className="bar"
        onSubmit={(event) => {
          event.preventDefault();
          setDrawn(pending);
        }}
      >
        <div className="field date">
          <label htmlFor="plot-from">{COPY.plot.fromLabel}</label>
          <input
            id="plot-from"
            type="date"
            value={startDate}
            onChange={(event) => {
              setStartDate(event.target.value);
            }}
          />
        </div>
        <div className="field date">
          <label htmlFor="plot-to">{COPY.plot.toLabel}</label>
          <input
            id="plot-to"
            type="date"
            value={endDate}
            onChange={(event) => {
              setEndDate(event.target.value);
            }}
          />
        </div>
        <div>
          <button type="submit" className="btn primary" disabled={!isPlanReadable}>
            {COPY.plot.plotSpan}
          </button>
        </div>
      </form>

      <div className="cols plot">
        <div>
          {drawn === null ? (
            <Panel title={COPY.plot.title}>
              <p className="note">{COPY.plot.empty}</p>
            </Panel>
          ) : (
            <AsyncSection
              isPending={bars.isPending || (isFrameWanted && frame.isPending)}
              error={bars.error ?? frame.error}
              data={bars.data}
              emptyMessage={COPY.plot.empty}
              onRetry={redraw}
            >
              {(data) => (
                <Panel
                  title={COPY_PLOT.chartTitle(symbol, indicatorCount)}
                  subtitle={COPY_PLOT.sessionCount(formatCount(data.dates.length))}
                >
                  <div className="body">
                    <CandleChart
                      model={plot}
                      priceTitle={COPY_PLOT.headTitle(symbol)}
                      ariaLabel={COPY_PLOT.chartAriaLabel(
                        symbol,
                        data.dates[0] ?? MISSING_VALUE,
                        data.dates[data.dates.length - 1] ?? MISSING_VALUE,
                        indicatorCount,
                      )}
                    />
                  </div>
                </Panel>
              )}
            </AsyncSection>
          )}
          {isPlanReadable ? (
            <AsyncSection<BarFetchPlan>
              isPending={plan.isPending}
              error={plan.error}
              data={plan.data}
              emptyMessage={COPY_PLOT.planEmpty}
              onRetry={() => void plan.refetch()}
            >
              {(data) => <p className="hint">{planCaption(data)}</p>}
            </AsyncSection>
          ) : null}
        </div>

        <div>
          <Panel title={COPY.plot.layersTitle} subtitle={COPY_PLOT.layersSubtitle}>
            <div className="body stack">
              <AsyncSection<Page<IndicatorRegistryEntry>>
                isPending={indicators.isPending}
                error={indicators.error}
                data={indicators.data}
                isEmpty={(page) => page.items.length === NO_ITEMS}
                emptyMessage={COPY_PLOT.layersEmpty}
                onRetry={() => void indicators.refetch()}
              >
                {(page) => (
                  <div className="layers">
                    {page.items.map((entry) => (
                      <label className="layer" key={entry.indicator_key}>
                        <input
                          type="checkbox"
                          checked={selected.includes(entry.active_config.id)}
                          onChange={() => {
                            toggle(entry.active_config.id);
                          }}
                        />
                        <span
                          className="sw"
                          style={{ background: plot.colourOf(entry.output_name) }}
                        />
                        <span className="nm">
                          {entry.label} v{entry.active_config.version_number}
                        </span>
                        <span className="pane">
                          {entry.active_config.plot_axis === PLOT_AXIS_PRICE
                            ? COPY_PLOT.paneLabel.price
                            : COPY_PLOT.paneLabel.oscillator}
                        </span>
                      </label>
                    ))}
                  </div>
                )}
              </AsyncSection>
              <p className="hint">{COPY.indicators.lead}</p>
            </div>
          </Panel>
        </div>
      </div>
    </section>
  );
};

export const PlotPage = () => {
  const [params] = useSearchParams();
  const symbol = params.get(SYMBOL_PARAM) ?? '';

  if (symbol === '') {
    return (
      <section className="screen">
        <p className="crumb">{`${COPY.shell.tickers} / ${MISSING_VALUE}`}</p>
        <ScreenHead title={COPY.plot.title} />
        <EmptyState
          message={COPY_PLOT.noSymbol}
          action={
            <Link className="btn primary" to={ROUTES.tickers}>
              {COPY_PLOT.openTicker}
            </Link>
          }
        />
      </section>
    );
  }

  return <PlotBody key={symbol} symbol={symbol} />;
};

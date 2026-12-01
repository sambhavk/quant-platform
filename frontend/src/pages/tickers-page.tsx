/**
 * Tickers (s-tickers, S-12.1, S-25.2 G-2 and G-3).
 *
 * There is no add form, by design: a symbol is resolved against the vendor on
 * first use, so the one control is "open a ticker" and the table is what you
 * have worked on. Every column comes back with the page, which is what G-3
 * exists for.
 */
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { NO_ITEMS } from '@/constants/config';
import { AsyncSection } from '@/components/async-section';
import { DataTable, type TableColumn } from '@/components/data-table';
import { ErrorState } from '@/components/error-state';
import { Panel } from '@/components/panel';
import { ScreenHead } from '@/components/screen-head';
import { COPY } from '@/constants/copy';
import { formatCount, formatDate, formatMoment } from '@/constants/formats';
import { plotPath } from '@/constants/routes';
import { useResolveSymbol, useSymbols } from '@/hooks/use-symbols';
import type { Page, SymbolSummary } from '@/types/domain';

const DAILY_TIMEFRAME_LABEL = 'Daily';

const columns = (onPlot: (symbol: string) => void): readonly TableColumn<SymbolSummary>[] => [
  { header: COPY.tickers.columns.ticker, align: 'key', render: (row) => row.symbol },
  { header: COPY.tickers.columns.company, render: (row) => row.name ?? COPY.tickers.neverUsed },
  { header: COPY.tickers.columns.exchange, align: 'key', render: (row) => row.exchange },
  {
    header: COPY.tickers.columns.earliest,
    align: 'key',
    render: (row) => formatDate(row.first_bar_date),
  },
  {
    header: COPY.tickers.columns.latest,
    align: 'key',
    render: (row) => formatDate(row.last_bar_date),
  },
  {
    header: COPY.tickers.columns.usedBy,
    align: 'number',
    render: (row) => formatCount(row.used_by_strategy_count),
  },
  {
    header: COPY.tickers.columns.lastUsed,
    align: 'key',
    render: (row) => formatMoment(row.last_used_at),
  },
  {
    header: '',
    render: (row) => (
      <button
        type="button"
        className="btn quiet"
        onClick={() => {
          onPlot(row.symbol);
        }}
      >
        {COPY.tickers.plotAction}
      </button>
    ),
  },
];

export const TickersPage = () => {
  const navigate = useNavigate();
  const [typed, setTyped] = useState('');
  const symbols = useSymbols();
  const openPlot = (symbol: string) => {
    void navigate(plotPath(symbol));
  };
  const resolve = useResolveSymbol((record) => {
    openPlot(record.symbol);
  });

  return (
    <section className="screen">
      <ScreenHead title={COPY.tickers.title} lead={COPY.tickers.lead} />

      <form
        className="bar"
        onSubmit={(event) => {
          event.preventDefault();
          if (typed.trim() !== '') resolve.mutate(typed.trim());
        }}
      >
        <div className="field grow">
          <label htmlFor="ticker-search">{COPY.tickers.searchLabel}</label>
          <input
            id="ticker-search"
            value={typed}
            placeholder={COPY.tickers.searchPlaceholder}
            onChange={(event) => {
              setTyped(event.target.value);
            }}
          />
        </div>
        <div className="field">
          <label htmlFor="ticker-timeframe">{COPY.tickers.timeframeLabel}</label>
          <select id="ticker-timeframe" defaultValue={DAILY_TIMEFRAME_LABEL}>
            <option value={DAILY_TIMEFRAME_LABEL}>{DAILY_TIMEFRAME_LABEL}</option>
          </select>
        </div>
        <div>
          <button type="submit" className="btn primary" disabled={resolve.isPending}>
            {resolve.isPending ? COPY.tickers.resolving : COPY.tickers.plotIt}
          </button>
        </div>
      </form>
      <p className="note spaced">{COPY.tickers.resolveNote}</p>
      {resolve.isError ? <ErrorState error={resolve.error} /> : null}

      <AsyncSection<Page<SymbolSummary>>
        isPending={symbols.isPending}
        error={symbols.error}
        data={symbols.data}
        isEmpty={(page) => page.items.length === NO_ITEMS}
        emptyMessage={COPY.tickers.empty}
        onRetry={() => void symbols.refetch()}
      >
        {(page) => (
          <Panel
            title={COPY.tickers.tableTitle}
            subtitle={`${String(page.total)} · ${COPY.tickers.tableSubtitle}`}
          >
            <DataTable
              columns={columns(openPlot)}
              rows={page.items}
              rowKey={(row) => String(row.id)}
              caption={COPY.tickers.caption}
            />
          </Panel>
        )}
      </AsyncSection>

      <p className="note">{COPY.tickers.footNote}</p>
    </section>
  );
};

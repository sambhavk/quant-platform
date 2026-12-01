/**
 * The name and ticker a strategy is created with (S-12.4, S-25.2 G-3).
 *
 * Creating is a separate step from saving a version because a strategy with no
 * version is a real state the list shows as `draft_only`: the person names the
 * thing first and builds rules on it after (decision D-A).
 */
import { useState } from 'react';
import { COPY } from '@/constants/copy';
import { COPY_BUILDER, DEFAULT_SEED } from '@/constants/copy-builder';
import { ErrorState } from './error-state';
import type { SymbolSummary } from '@/types/domain';

interface StrategyBasicsPanelProps {
  symbols: readonly SymbolSummary[];
  isCreating: boolean;
  error: unknown;
  onCreate: (name: string, symbolId: number, seed: number) => void;
  /** The tickers read's own state: while it is in flight or refused, "no
   * ticker opened yet" would be a false statement rather than an empty one. */
  isPending?: boolean;
  loadError?: unknown;
}

const NO_SYMBOL = 0;
const NO_SYMBOLS = 0;

export const StrategyBasicsPanel = ({
  symbols,
  isCreating,
  error,
  onCreate,
  isPending = false,
  loadError = null,
}: StrategyBasicsPanelProps) => {
  const [name, setName] = useState('');
  const [symbolId, setSymbolId] = useState(NO_SYMBOL);
  const [seed, setSeed] = useState(DEFAULT_SEED);
  const isReady = name.trim() !== '' && symbolId !== NO_SYMBOL;
  const tickerPrompt = isPending
    ? COPY.states.loadingLabel
    : symbols.length === NO_SYMBOLS
      ? COPY_BUILDER.basics.tickerEmpty
      : COPY_BUILDER.basics.tickerPlaceholder;

  return (
    <div className="panel">
      <header>
        <h2>{COPY_BUILDER.basics.title}</h2>
        <p>{COPY_BUILDER.basics.subtitle}</p>
      </header>
      <div className="body">
        <div className="row">
          <div className="field grow">
            <label htmlFor="strategy-name">{COPY.builder.nameLabel}</label>
            <input
              id="strategy-name"
              value={name}
              onChange={(event) => {
                setName(event.target.value);
              }}
            />
          </div>
          <div className="field grow">
            <label htmlFor="strategy-symbol">{COPY.builder.symbolLabel}</label>
            <select
              id="strategy-symbol"
              value={String(symbolId)}
              disabled={symbols.length === 0}
              onChange={(event) => {
                setSymbolId(Number(event.target.value));
              }}
            >
              <option value={String(NO_SYMBOL)}>{tickerPrompt}</option>
              {symbols.map((symbol) => (
                <option key={symbol.id} value={String(symbol.id)}>
                  {symbol.symbol}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="strategy-seed">{COPY.builder.seedLabel}</label>
            <input
              id="strategy-seed"
              type="number"
              value={String(seed)}
              onChange={(event) => {
                setSeed(Number(event.target.value));
              }}
            />
          </div>
        </div>
        <div className="row">
          <button
            type="button"
            className="btn primary"
            disabled={!isReady || isCreating}
            onClick={() => {
              onCreate(name.trim(), symbolId, seed);
            }}
          >
            {isCreating ? COPY_BUILDER.basics.creating : COPY_BUILDER.basics.create}
          </button>
          {isReady ? null : <span className="hint">{COPY_BUILDER.basics.needsName}</span>}
        </div>
        {loadError === null || loadError === undefined ? null : (
          <ErrorState error={loadError} />
        )}
        {error === null || error === undefined ? null : <ErrorState error={error} />}
      </div>
    </div>
  );
};

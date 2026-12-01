/**
 * Which indicators a strategy version reads, and which configuration of each
 * (S-12.4, S-25.2 G-1).
 *
 * A draft never pins a configuration id: saving adopts whatever is active in
 * the registry, which is the only thing either builder offers (decision D-B).
 * So this panel shows the active configuration beside each chosen indicator
 * and says plainly that saving adopts it, rather than offering a version
 * dropdown that would imply a choice the API does not take.
 */
import { Link } from 'react-router-dom';
import { COPY_BUILDER } from '@/constants/copy-builder';
import { formatParameterMap } from '@/constants/formats';
import { indicatorPath } from '@/constants/routes';
import type { IndicatorRegistryEntry } from '@/types/domain';
import type { IndicatorSelection } from '@/types/strategy-config';

interface IndicatorSelectionPanelProps {
  entries: readonly IndicatorRegistryEntry[];
  selected: readonly IndicatorSelection[];
  onChange: (selected: IndicatorSelection[]) => void;
  isStalePinned: boolean;
}

const selectionOf = (entry: IndicatorRegistryEntry): IndicatorSelection => ({
  indicator_key: entry.indicator_key,
  column_name: entry.output_name,
});

export const IndicatorSelectionPanel = ({
  entries,
  selected,
  onChange,
  isStalePinned,
}: IndicatorSelectionPanelProps) => {
  const isChosen = (entry: IndicatorRegistryEntry) =>
    selected.some((one) => one.indicator_key === entry.indicator_key);

  const toggle = (entry: IndicatorRegistryEntry) => {
    onChange(
      isChosen(entry)
        ? selected.filter((one) => one.indicator_key !== entry.indicator_key)
        : [...selected, selectionOf(entry)],
    );
  };

  return (
    <div className="panel">
      <header>
        <h2>{COPY_BUILDER.indicators.title}</h2>
        <p>{COPY_BUILDER.indicators.subtitle}</p>
      </header>
      <div className="body stack">
        <fieldset className="rules">
          <legend>{COPY_BUILDER.indicators.chooseLabel}</legend>
          {entries.map((entry) => (
            <label
              className={isChosen(entry) ? 'feat featrow pinned' : 'feat featrow'}
              key={entry.indicator_key}
            >
              <input
                type="checkbox"
                checked={isChosen(entry)}
                onChange={() => {
                  toggle(entry);
                }}
              />
              <span className="nm">{entry.label}</span>
              <span className="k">
                v{String(entry.active_config.version_number)} ·{' '}
                {formatParameterMap(entry.active_config.parameters)}
              </span>
              <span className="warm">
                {COPY_BUILDER.indicators.warmupPrefix} {String(entry.active_config.warmup_bars)}
              </span>
            </label>
          ))}
        </fieldset>
        <p className={isStalePinned ? 'note warnnote' : 'note'}>
          {isStalePinned
            ? COPY_BUILDER.indicators.staleNote
            : COPY_BUILDER.indicators.adoptNote}
        </p>
        <div className="row">
          {selected.map((one) => (
            <Link
              className="btn sm"
              to={indicatorPath(one.indicator_key)}
              key={one.indicator_key}
            >
              {COPY_BUILDER.indicators.openIndicator(one.indicator_key)}
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
};

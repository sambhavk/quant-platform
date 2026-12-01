/**
 * The one entity dropdown every screen's registry choice is an instance of
 * (S-12.0, R-18).
 *
 * It knows the registry path and nothing else about what it is offering, so a
 * new implementation registered on the backend appears in the list with no
 * change to any screen (AC-ext-5).
 */
import { useEffect, useId } from 'react';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import type { CatalogRegistry } from '@/services/catalog-service';
import { useCatalog } from '@/hooks/use-catalog';
import { ErrorState } from './error-state';
import type { CatalogEntry } from '@/types/domain';

interface CatalogSelectProps {
  catalog: CatalogRegistry;
  value: string;
  onChange: (key: string) => void;
  label: string;
  filter?: (entry: CatalogEntry) => boolean;
}

export const CatalogSelect = ({
  catalog,
  value,
  onChange,
  label,
  filter,
}: CatalogSelectProps) => {
  const selectId = useId();
  const entries = useCatalog(catalog);

  const offered = (entries.data?.items ?? []).filter((entry) => filter?.(entry) ?? true);
  const first = offered[0]?.key;

  /**
   * A select whose value is not one of its options shows the first option
   * while holding something else, so an unset value adopts the first
   * registered entry as soon as the catalog arrives. That keeps the default a
   * registry fact rather than a key written into a screen (R-18).
   */
  useEffect(() => {
    if (value === '' && first !== undefined) onChange(first);
  }, [value, first, onChange]);

  if (entries.error !== null) {
    return <ErrorState error={entries.error} onRetry={() => void entries.refetch()} />;
  }

  return (
    <div className="field">
      <label htmlFor={selectId}>{label}</label>
      <select
        id={selectId}
        value={value}
        disabled={entries.isPending || offered.length === 0}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      >
        {entries.isPending ? <option value="">{COPY_INDICATORS.catalogLoading}</option> : null}
        {!entries.isPending && offered.length === 0 ? (
          <option value="">{COPY_INDICATORS.catalogEmpty}</option>
        ) : null}
        {offered.map((entry) => (
          <option key={entry.key} value={entry.key}>
            {entry.label}
          </option>
        ))}
      </select>
    </div>
  );
};

/**
 * The Method dropdown on the Search tab (S-25.2 G-5).
 *
 * Not the generic `CatalogSelect`: that one offers a whole registry and posts
 * the entry's own key, and the search registry is keyed by learner family
 * rather than by method. What a search request names is a `search_key` the
 * version's family offers, so the options come from the family's method list.
 */
import { useEffect, useId } from 'react';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import type { SearchMethodOption } from '@/hooks/use-search-methods';
import { ErrorState } from './error-state';

interface SearchMethodSelectProps {
  options: readonly SearchMethodOption[];
  value: string;
  onChange: (searchKey: string) => void;
  label: string;
  isPending: boolean;
  error: unknown;
  onRetry: () => void;
}

export const SearchMethodSelect = ({
  options,
  value,
  onChange,
  label,
  isPending,
  error,
  onRetry,
}: SearchMethodSelectProps) => {
  const selectId = useId();
  const first = options[0]?.searchKey;
  const isOffered = options.some((option) => option.searchKey === value);

  /**
   * A select whose value is not one of its options shows the first option
   * while holding something else. That happens on the first render, and again
   * when the version's family changes under a method only the old family
   * offered - which is the request the backend refuses.
   */
  useEffect(() => {
    if (!isOffered && first !== undefined) onChange(first);
  }, [isOffered, first, onChange]);

  if (error !== null && error !== undefined) {
    return <ErrorState error={error} onRetry={onRetry} />;
  }

  return (
    <div className="field">
      <label htmlFor={selectId}>{label}</label>
      <select
        id={selectId}
        value={value}
        disabled={isPending || options.length === 0}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      >
        {isPending ? <option value="">{COPY_INDICATORS.catalogLoading}</option> : null}
        {!isPending && options.length === 0 ? (
          <option value="">{COPY_INDICATORS.catalogEmpty}</option>
        ) : null}
        {options.map((option) => (
          <option key={option.searchKey} value={option.searchKey}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
};

/**
 * The methods one learner family may be searched with (S-25.2 G-5).
 *
 * The search catalog is keyed by family, and a family's entry carries the
 * methods it offers: its own, and the opt-out that fits the learner's values
 * once. The list is read from that entry rather than assembled here, because
 * `search_key` is what the start-search request names and a method the family
 * does not offer is refused - which is what a screen offering every family's
 * methods at once would send.
 */
import { useMemo } from 'react';
import { useCatalog } from './use-catalog';
import type { CatalogEntry } from '@/types/domain';

export interface SearchMethodOption {
  searchKey: string;
  label: string;
  /**
   * The values this method varies by default, one list per hyperparameter it
   * searches, in the order it enumerates them. Empty for a method that varies
   * nothing, which is how the Search tab knows there is no grid to offer
   * without naming the opt-out itself.
   */
  candidateGrid: Record<string, readonly number[]>;
  /**
   * How many times each candidate is fitted. The registry guarantees at least
   * one, which is the floor a missing field falls back to rather than zero: a
   * grid that ran no fits at all is not a thing the catalog can describe.
   */
  repeatCount: number;
}

const SINGLE_FIT = 1;

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const isFiniteNumber = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value);

const gridOf = (value: unknown): Record<string, readonly number[]> => {
  if (!isRecord(value)) return {};
  return Object.fromEntries(
    Object.entries(value).flatMap(([name, candidates]) =>
      Array.isArray(candidates) ? [[name, candidates.filter(isFiniteNumber)]] : [],
    ),
  );
};

/**
 * `extra` is an untyped document in the schema, because what a registry says
 * about its members is the registry's own business, so every field is checked
 * here rather than trusted.
 */
const optionsOf = (entry: CatalogEntry | undefined): SearchMethodOption[] => {
  const methods = entry?.extra['methods'];
  if (!Array.isArray(methods)) return [];
  return methods.filter(isRecord).flatMap((method) => {
    const searchKey = method['search_key'];
    const label = method['label'];
    if (typeof searchKey !== 'string') return [];
    return [
      {
        searchKey,
        label: typeof label === 'string' ? label : searchKey,
        candidateGrid: gridOf(method['candidate_grid']),
        repeatCount: isFiniteNumber(method['repeat_count'])
          ? method['repeat_count']
          : SINGLE_FIT,
      },
    ];
  });
};

export const useSearchMethods = (learnerKey: string) => {
  const catalog = useCatalog('search-methods');
  const items = catalog.data?.items;

  const options = useMemo(
    () => optionsOf((items ?? []).find((entry) => entry.key === learnerKey)),
    [items, learnerKey],
  );

  return {
    options,
    isPending: catalog.isPending,
    error: catalog.error,
    refetch: () => void catalog.refetch(),
  };
};

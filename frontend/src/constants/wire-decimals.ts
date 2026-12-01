/**
 * Decimals that cross the wire as strings (S-12.6).
 *
 * Money and costs are written as strings by the backend so no cent is lost to
 * a float, which leaves every screen that prints one with the same two jobs:
 * read the string back as a number without turning a malformed one into
 * `NaN` on the page, and print it with a fixed number of decimals. Both live
 * here rather than in a screen, because a cost must read the same way
 * wherever it is shown.
 */
import { formatMoney } from './formats';

const ZERO_TOTAL = 0;
const EMPTY_FIELD = '';

/** A wire value as a number, or null when it is not a finite one. */
export const parseWireNumber = (value: unknown): number | null => {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null;
  if (typeof value !== 'string') return null;
  // `Number('')` is 0, and an empty field is an absent figure, not a zero one.
  if (value.trim() === EMPTY_FIELD) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};

export const formatWireDecimal = (value: unknown, digits?: number): string =>
  formatMoney(parseWireNumber(value), digits);

/**
 * A column's total, or null when any row of it could not be read.
 *
 * Counting an absent figure as zero would print a total that looks complete
 * and is not: a fill whose cost breakdown carries no impact component would
 * silently understate the impact column. A dash says what is true.
 */
export const sumWireNumbers = (values: readonly (number | null)[]): number | null =>
  values.reduce<number | null>(
    (total, value) => (total === null || value === null ? null : total + value),
    ZERO_TOTAL,
  );

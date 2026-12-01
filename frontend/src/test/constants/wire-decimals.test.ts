/**
 * A total is only a total when every row of it could be read (S-12.6).
 *
 * The fills table sums a page's costs. Counting a fill whose cost component is
 * absent as zero would print a figure that looks complete and understates what
 * the run paid, so the sum refuses instead.
 */
import { describe, expect, it } from 'vitest';
import { MISSING_VALUE } from '@/constants/formats';
import { formatWireDecimal, parseWireNumber, sumWireNumbers } from '@/constants/wire-decimals';

describe('wire decimals', () => {
  it('reads an empty field as absent, not as zero', () => {
    expect(parseWireNumber('')).toBeNull();
    expect(parseWireNumber('  ')).toBeNull();
    expect(parseWireNumber('12.50')).toBe(12.5);
  });

  it('refuses a total when any row is absent', () => {
    expect(sumWireNumbers([1.5, 2.25])).toBe(3.75);
    expect(sumWireNumbers([1.5, null])).toBeNull();
    expect(formatWireDecimal(sumWireNumbers([1.5, null]))).toBe(MISSING_VALUE);
  });
});

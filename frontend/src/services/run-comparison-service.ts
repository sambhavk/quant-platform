/**
 * The one call the Compare screen makes (S-12.8).
 *
 * Its own service rather than a corner of `run-service`: comparing is a
 * different question from reading one run. The alignment and scaling
 * vocabulary is in `constants/comparison.ts`, because the screen renders its
 * controls from the same names this sends.
 */
import type { ComparisonAlign, ComparisonNormalize } from '@/constants/comparison';
import { ENDPOINTS } from '@/constants/endpoints';
import { request } from './api-client';
import type { RunComparison } from '@/types/domain';

export interface RunComparisonQuery {
  runIds: readonly number[];
  align?: ComparisonAlign | undefined;
  normalize?: ComparisonNormalize | undefined;
}

export const readRunComparison = (query: RunComparisonQuery): Promise<RunComparison> =>
  request<RunComparison>(ENDPOINTS.runCompare, {
    query: {
      run_ids: [...query.runIds],
      align: query.align,
      normalize: query.normalize,
    },
  });

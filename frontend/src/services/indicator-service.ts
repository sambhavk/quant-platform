/** The indicator registry and its configuration versions (S-25.2 G-1). */
import { ENDPOINTS } from '@/constants/endpoints';
import { request, requestNoContent } from './api-client';
import type {
  IndicatorConfigVersion,
  IndicatorDetail,
  IndicatorRegistryEntry,
  IndicatorStrategyUsage,
  Page,
} from '@/types/domain';

export const listIndicators = (): Promise<Page<IndicatorRegistryEntry>> =>
  request<Page<IndicatorRegistryEntry>>(ENDPOINTS.indicators);

export const readIndicator = (indicatorKey: string): Promise<IndicatorDetail> =>
  request<IndicatorDetail>(ENDPOINTS.indicatorByKey(indicatorKey));

export const listIndicatorVersions = (
  indicatorKey: string,
): Promise<Page<IndicatorConfigVersion>> =>
  request<Page<IndicatorConfigVersion>>(ENDPOINTS.indicatorVersions(indicatorKey));

export const listIndicatorStrategies = (
  indicatorKey: string,
): Promise<Page<IndicatorStrategyUsage>> =>
  request<Page<IndicatorStrategyUsage>>(ENDPOINTS.indicatorStrategies(indicatorKey));

/** What the person chose by hand, as the create request names it (R-6). */
export type ParameterChoiceMap = Record<string, { mode: 'manual'; value: number | string }>;

/** The fields of a new version that are not a parameter choice. */
export interface IndicatorVersionNotes {
  plotAxis?: string;
  readingNote?: string;
  caveatNote?: string;
}

/**
 * A configuration is never updated: saving one writes a new version and the
 * previous one stays readable, because a strategy pinned to it still means
 * what it meant (S-25.2 G-1).
 *
 * A parameter the person did not touch is absent from `parameterChoices`, so
 * the server resolves it from the catalog default and records its provenance
 * as `default` rather than `manual` (R-6).
 */
export const saveIndicatorVersion = (
  indicatorKey: string,
  parameterChoices: ParameterChoiceMap,
  notes: IndicatorVersionNotes = {},
): Promise<IndicatorConfigVersion> =>
  request<IndicatorConfigVersion>(ENDPOINTS.indicatorVersions(indicatorKey), {
    method: 'POST',
    body: {
      parameter_choices: parameterChoices,
      ...(notes.plotAxis === undefined ? {} : { plot_axis: notes.plotAxis }),
      ...(notes.readingNote === undefined ? {} : { reading_note: notes.readingNote }),
      ...(notes.caveatNote === undefined ? {} : { caveat_note: notes.caveatNote }),
    },
  });

export const deleteIndicatorVersion = (
  indicatorKey: string,
  versionNumber: number,
): Promise<void> =>
  requestNoContent(ENDPOINTS.indicatorVersionByNumber(indicatorKey, versionNumber), {
    method: 'DELETE',
  });

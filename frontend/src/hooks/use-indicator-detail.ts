/**
 * The indicator detail screen's reads, its draft configuration and its two
 * writes (S-12.4, S-25.2 G-1, R-6).
 *
 * A configuration is immutable, so there is no update: saving posts a new
 * version. The draft starts from the active version's own parameters, because
 * that is what the screen is showing and what the person is editing.
 *
 * What gets posted follows from how the server resolves a body: an omitted
 * choice is resolved from the *catalog* default, not from the active version
 * (`ParameterResolver.resolve`). So a parameter is posted as a manual choice
 * whenever its value differs from the catalog default, whether the person
 * typed it or the active version already carried it. Omitting it would
 * silently revert the active version's value to the default, and the person
 * never asked for that.
 */
import { useCallback, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  LIST_STALE_TIME_MS,
  PARAMETER_KIND_ENUM,
  PARAMETER_KIND_INT,
} from '@/constants/config';
import { COPY_INDICATORS } from '@/constants/copy-indicators';
import {
  deleteIndicatorVersion,
  listIndicatorStrategies,
  listIndicatorVersions,
  readIndicator,
  saveIndicatorVersion,
  type IndicatorVersionNotes,
  type ParameterChoiceMap,
} from '@/services/indicator-service';
import { INDICATORS_KEY } from './use-indicators';
import type { IndicatorDetail } from '@/types/domain';

export const INDICATOR_DETAIL_KEY = 'indicator-detail';
export const INDICATOR_VERSIONS_KEY = 'indicator-versions';
export const INDICATOR_STRATEGIES_KEY = 'indicator-strategies';

const EMPTY_NOTE = '';

export const useIndicatorDetail = (indicatorKey: string) =>
  useQuery({
    queryKey: [INDICATOR_DETAIL_KEY, indicatorKey],
    queryFn: () => readIndicator(indicatorKey),
  });

export const useIndicatorVersions = (indicatorKey: string) =>
  useQuery({
    queryKey: [INDICATOR_VERSIONS_KEY, indicatorKey],
    queryFn: () => listIndicatorVersions(indicatorKey),
    staleTime: LIST_STALE_TIME_MS,
  });

export const useIndicatorStrategies = (indicatorKey: string) =>
  useQuery({
    queryKey: [INDICATOR_STRATEGIES_KEY, indicatorKey],
    queryFn: () => listIndicatorStrategies(indicatorKey),
    staleTime: LIST_STALE_TIME_MS,
  });

const isChoiceParameter = (kind: string, allowedValues: string[] | null | undefined) =>
  kind === PARAMETER_KIND_ENUM || (allowedValues ?? []).length > 0;

/**
 * Why the typed value is refused, read from the parameter's own declared
 * bounds: the message must name the same bound the server would, so the bound
 * is never written out as a literal here.
 */
const describeRefusal = (
  typed: string,
  kind: string,
  minimum: number | null | undefined,
  maximum: number | null | undefined,
  allowedValues: string[] | null | undefined,
): string | undefined => {
  if (isChoiceParameter(kind, allowedValues)) {
    return (allowedValues ?? []).includes(typed)
      ? undefined
      : COPY_INDICATORS.parameters.notAllowed;
  }
  const asNumber = Number(typed);
  if (typed.trim() === EMPTY_NOTE || Number.isNaN(asNumber)) {
    return COPY_INDICATORS.parameters.notANumber;
  }
  if (minimum !== null && minimum !== undefined && asNumber < minimum) {
    return COPY_INDICATORS.parameters.belowMinimum(minimum);
  }
  if (maximum !== null && maximum !== undefined && asNumber > maximum) {
    return COPY_INDICATORS.parameters.aboveMaximum(maximum);
  }
  if (kind === PARAMETER_KIND_INT && !Number.isInteger(asNumber)) {
    return COPY_INDICATORS.parameters.notAWholeNumber;
  }
  return undefined;
};

const coerce = (
  typed: string,
  kind: string,
  allowedValues: string[] | null | undefined,
): number | string => (isChoiceParameter(kind, allowedValues) ? typed : Number(typed));

export interface IndicatorDraft {
  valueFor: (name: string) => number | string;
  isModified: (name: string) => boolean;
  errorFor: (name: string) => string | undefined;
  setParameter: (name: string, typed: string) => void;
  resetParameter: (name: string) => void;
  plotAxis: string;
  setPlotAxis: (axis: string) => void;
  readingNote: string;
  setReadingNote: (note: string) => void;
  caveatNote: string;
  setCaveatNote: (note: string) => void;
  hasChanges: boolean;
  isValid: boolean;
  /** Drop every typed parameter and note, leaving the read version showing. */
  reset: () => void;
  parameterChoices: ParameterChoiceMap;
  notes: IndicatorVersionNotes;
}

/**
 * The draft a person builds on top of a read indicator. Every parameter starts
 * at the active version's value, falling back to the catalog default only for
 * a parameter that version does not carry.
 */
export const useIndicatorDraft = (detail: IndicatorDetail | undefined): IndicatorDraft => {
  const [typedByName, setTypedByName] = useState<Record<string, string>>({});
  const [plotAxisChoice, setPlotAxisChoice] = useState<string | null>(null);
  const [readingNoteDraft, setReadingNoteDraft] = useState<string | null>(null);
  const [caveatNoteDraft, setCaveatNoteDraft] = useState<string | null>(null);

  const parameters = useMemo(() => detail?.parameters ?? [], [detail]);
  const activeAxis = detail?.active_config.plot_axis ?? EMPTY_NOTE;
  const activeReading = detail?.active_config.reading_note ?? EMPTY_NOTE;
  const activeCaveat = detail?.active_config.caveat_note ?? EMPTY_NOTE;

  const errorByName = useMemo(() => {
    const found: Record<string, string> = {};
    for (const parameter of parameters) {
      const typed = typedByName[parameter.name];
      if (typed === undefined) continue;
      const refusal = describeRefusal(
        typed,
        parameter.kind,
        parameter.minimum,
        parameter.maximum,
        parameter.allowed_values,
      );
      if (refusal !== undefined) found[parameter.name] = refusal;
    }
    return found;
  }, [parameters, typedByName]);

  const parameterChoices = useMemo(() => {
    const choices: ParameterChoiceMap = {};
    for (const parameter of parameters) {
      if (errorByName[parameter.name] !== undefined) continue;
      const typed = typedByName[parameter.name];
      const value =
        typed === undefined
          ? parameter.value
          : coerce(typed, parameter.kind, parameter.allowed_values);
      if (value === parameter.default) continue;
      choices[parameter.name] = { mode: 'manual', value };
    }
    return choices;
  }, [parameters, typedByName, errorByName]);

  /**
   * The value the screen shows for a parameter nobody has typed over. The
   * server already resolved it: `value` is the active version's own, falling
   * back to the catalog default for a parameter that version does not carry.
   */
  const savedByName = useMemo(() => {
    const saved: Record<string, number | string> = {};
    for (const parameter of parameters) saved[parameter.name] = parameter.value;
    return saved;
  }, [parameters]);

  const valueFor = useCallback(
    (name: string): number | string => typedByName[name] ?? savedByName[name] ?? EMPTY_NOTE,
    [typedByName, savedByName],
  );

  const setParameter = useCallback((name: string, typed: string) => {
    setTypedByName((previous) => ({ ...previous, [name]: typed }));
  }, []);

  const reset = useCallback(() => {
    setTypedByName({});
    setPlotAxisChoice(null);
    setReadingNoteDraft(null);
    setCaveatNoteDraft(null);
  }, []);

  const resetParameter = useCallback((name: string) => {
    setTypedByName((previous) =>
      Object.fromEntries(Object.entries(previous).filter(([touched]) => touched !== name)),
    );
  }, []);

  const isAnyParameterRetyped = Object.entries(typedByName).some(
    ([name, typed]) => typed !== String(savedByName[name]),
  );

  const plotAxis = plotAxisChoice ?? activeAxis;
  const readingNote = readingNoteDraft ?? activeReading;
  const caveatNote = caveatNoteDraft ?? activeCaveat;

  const notes: IndicatorVersionNotes = {
    ...(plotAxis === activeAxis ? {} : { plotAxis }),
    ...(readingNote === activeReading ? {} : { readingNote }),
    ...(caveatNote === activeCaveat ? {} : { caveatNote }),
  };

  return {
    valueFor,
    isModified: (name) => {
      const typed = typedByName[name];
      return typed !== undefined && typed !== String(savedByName[name]);
    },
    errorFor: (name) => errorByName[name],
    setParameter,
    resetParameter,
    plotAxis,
    setPlotAxis: setPlotAxisChoice,
    readingNote,
    setReadingNote: setReadingNoteDraft,
    caveatNote,
    setCaveatNote: setCaveatNoteDraft,
    hasChanges: isAnyParameterRetyped || Object.keys(notes).length > 0,
    isValid: Object.keys(errorByName).length === 0,
    reset,
    parameterChoices,
    notes,
  };
};

const useIndicatorInvalidation = (indicatorKey: string) => {
  const queryClient = useQueryClient();
  return useCallback(async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: [INDICATORS_KEY] }),
      queryClient.invalidateQueries({ queryKey: [INDICATOR_DETAIL_KEY, indicatorKey] }),
      queryClient.invalidateQueries({ queryKey: [INDICATOR_VERSIONS_KEY, indicatorKey] }),
      queryClient.invalidateQueries({ queryKey: [INDICATOR_STRATEGIES_KEY, indicatorKey] }),
    ]);
  }, [queryClient, indicatorKey]);
};

export interface IndicatorVersionSave {
  parameterChoices: ParameterChoiceMap;
  notes: IndicatorVersionNotes;
}

/**
 * Saving writes a new version and makes it active; the previous version stays
 * readable because a strategy pinned to it still means what it meant.
 */
export const useSaveIndicatorVersion = (indicatorKey: string, onSaved?: () => void) => {
  const invalidate = useIndicatorInvalidation(indicatorKey);
  return useMutation({
    mutationFn: (save: IndicatorVersionSave) =>
      saveIndicatorVersion(indicatorKey, save.parameterChoices, save.notes),
    onSuccess: async () => {
      await invalidate();
      onSaved?.();
    },
  });
};

/**
 * The server refuses a version that is active or pinned. The control stays
 * visible either way: the refusal is the answer, and it is shown.
 */
export const useDeleteIndicatorVersion = (indicatorKey: string) => {
  const invalidate = useIndicatorInvalidation(indicatorKey);
  return useMutation({
    mutationFn: (versionNumber: number) => deleteIndicatorVersion(indicatorKey, versionNumber),
    onSuccess: async () => {
      await invalidate();
    },
  });
};

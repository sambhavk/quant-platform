/**
 * The unsaved ML model strategy in front of the person (S-12.5).
 *
 * The draft lives here and is written only on Save, which is what makes "a
 * version is only runnable once a model has been confirmed for it" true: the
 * configuration a search scored cannot have changed underneath the model that
 * search produced. Switching tabs never loses what was typed, because the
 * draft outlives the tab.
 */
import { useState } from 'react';
import { DEFAULT_SPLIT_KEY, SPLIT_KEY } from '@/constants/config';
import { DEFAULT_SEED } from '@/constants/copy-builder';
import type { StrategyVersion } from '@/types/domain';
import type {
  IndicatorSelection,
  MlStrategyConfig,
  ParameterChoices,
} from '@/types/strategy-config';

/** Mirrors the backend's own `MLStrategyConfig` defaults (S-6.10). */
const DEFAULT_MINIMUM_CONFIDENCE = 0.55;
const DEFAULT_MINIMUM_HOLDING_DAYS = 5;
const DEFAULT_BIN_COUNT = 10;

const EMPTY_KEY = '';

export type ParameterValues = Record<string, number>;

export interface MlDraft {
  seed: number;
  allowShort: boolean;
  indicators: IndicatorSelection[];
  learnerKey: string;
  learnerParameters: ParameterValues;
  labelBuilderKey: string;
  labelParameters: ParameterValues;
  binCount: number;
  minimumConfidence: number;
  minimumHoldingDays: number;
  firstSession: string;
  lastSession: string;
  splitKey: string;
  trainingEnd: string;
  validationEnd: string;
}

export const emptyMlDraft = (): MlDraft => ({
  seed: DEFAULT_SEED,
  allowShort: false,
  indicators: [],
  learnerKey: EMPTY_KEY,
  learnerParameters: {},
  labelBuilderKey: EMPTY_KEY,
  labelParameters: {},
  binCount: DEFAULT_BIN_COUNT,
  minimumConfidence: DEFAULT_MINIMUM_CONFIDENCE,
  minimumHoldingDays: DEFAULT_MINIMUM_HOLDING_DAYS,
  firstSession: EMPTY_KEY,
  lastSession: EMPTY_KEY,
  splitKey: DEFAULT_SPLIT_KEY,
  trainingEnd: EMPTY_KEY,
  validationEnd: EMPTY_KEY,
});

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const asText = (value: unknown, fallback: string): string =>
  typeof value === 'string' ? value : fallback;

const asNumber = (value: unknown, fallback: number): number =>
  typeof value === 'number' && Number.isFinite(value) ? value : fallback;

const asSelections = (value: unknown): IndicatorSelection[] =>
  Array.isArray(value)
    ? value.filter(isRecord).flatMap((entry) => {
        const indicatorKey = entry['indicator_key'];
        const columnName = entry['column_name'];
        if (typeof indicatorKey !== 'string' || typeof columnName !== 'string') return [];
        return [{ indicator_key: indicatorKey, column_name: columnName }];
      })
    : [];

/**
 * A parameter choice map read back as bare numbers: the `{mode, value}`
 * envelope is how it travels (D-6), and a draft only ever holds manual values
 * because that is the one mode a builder offers.
 */
const asParameterValues = (value: unknown): ParameterValues => {
  if (!isRecord(value)) return {};
  return Object.fromEntries(
    Object.entries(value).flatMap(([name, choice]) => {
      if (!isRecord(choice)) return [];
      const chosen = choice['value'];
      return typeof chosen === 'number' && Number.isFinite(chosen) ? [[name, chosen]] : [];
    }),
  );
};

/**
 * The saved version, read back as an editable draft. `config` is an untyped
 * document in the schema because the kind owns its shape, so every field is
 * checked here rather than trusted: a version saved by an older schema version
 * opens as a draft with the parts this builder understands.
 */
export const mlDraftFromVersion = (version: StrategyVersion): MlDraft => {
  const config = version.config;
  const empty = emptyMlDraft();
  const label = config['label'];
  const discretization = config['discretization'];
  return {
    seed: version.seed,
    allowShort: version.allow_short,
    indicators: asSelections(config['indicators']),
    learnerKey: asText(config['learner_key'], empty.learnerKey),
    learnerParameters: asParameterValues(config['learner_parameter_choices']),
    labelBuilderKey: isRecord(label)
      ? asText(label['label_builder_key'], empty.labelBuilderKey)
      : empty.labelBuilderKey,
    labelParameters: isRecord(label) ? asParameterValues(label['parameter_choices']) : {},
    binCount: isRecord(discretization)
      ? asNumber(discretization['bin_count'], empty.binCount)
      : empty.binCount,
    minimumConfidence: asNumber(config['minimum_confidence'], empty.minimumConfidence),
    minimumHoldingDays: asNumber(config['minimum_holding_days'], empty.minimumHoldingDays),
    firstSession: version.training_start ?? empty.firstSession,
    /**
     * A version stores where training and validation end, never where the
     * window does: the test period's far edge belongs to the run that reads
     * it, so the last session is asked for again rather than guessed from the
     * validation boundary.
     */
    lastSession: empty.lastSession,
    /**
     * A version that stores its boundaries opens as a custom split, because
     * those two dates are the split it was configured with: a preset would
     * redraw different boundaries from the same span and call them this
     * version's. A version saved before periods were stored keeps the preset.
     */
    splitKey:
      version.training_end === null || version.validation_end === null
        ? empty.splitKey
        : SPLIT_KEY.custom,
    trainingEnd: version.training_end ?? empty.trainingEnd,
    validationEnd: version.validation_end ?? empty.validationEnd,
  };
};

/**
 * The family a saved version was configured with.
 *
 * Read from the version rather than from the draft, because the draft may
 * have been edited since: a search runs against the saved version, so the
 * methods it may be searched with are the saved family's.
 */
export const mlLearnerKeyOf = (version: StrategyVersion): string =>
  asText(version.config['learner_key'], EMPTY_KEY);

/**
 * Whether the draft still says what the saved version says.
 *
 * Compared as serialized documents, which is sound here and nowhere else: both
 * sides are built by the two functions above, so the keys are in the same order
 * and every value is a string, a number, a boolean, or a plain record of those.
 *
 * It is what the discard button turns on. A draft opens as a copy of the saved
 * version, so with nothing edited there is nothing to discard.
 */
export const isMlDraftEdited = (draft: MlDraft, version: StrategyVersion | null): boolean =>
  JSON.stringify(draft) !==
  JSON.stringify(version === null ? emptyMlDraft() : mlDraftFromVersion(version));

const parameterChoicesOf = (values: ParameterValues): ParameterChoices =>
  Object.fromEntries(
    Object.entries(values).map(([name, value]) => [name, { mode: 'manual' as const, value }]),
  );

/**
 * The config document the ML kind validates. `discretization` is sent only
 * when the chosen family reads states: the backend refuses a configuration
 * that names bins a family cannot use, and `isDiscretized` is the catalog's
 * own answer rather than a key written into this file (R-18).
 */
export const mlConfigOf = (draft: MlDraft, isDiscretized: boolean): MlStrategyConfig => ({
  indicators: draft.indicators.map((selection) => ({
    indicator_key: selection.indicator_key,
    column_name: selection.column_name,
  })),
  learner_key: draft.learnerKey,
  learner_parameter_choices: parameterChoicesOf(draft.learnerParameters),
  label: {
    label_builder_key: draft.labelBuilderKey,
    parameter_choices: parameterChoicesOf(draft.labelParameters),
  },
  discretization: isDiscretized ? { bin_count: draft.binCount } : null,
  minimum_confidence: draft.minimumConfidence,
  minimum_holding_days: draft.minimumHoldingDays,
  allow_short: draft.allowShort,
});

/** Whether the split names its own boundaries rather than taking a preset. */
export const isCustomSplit = (draft: MlDraft): boolean => draft.splitKey === SPLIT_KEY.custom;

export const useMlDraft = () => {
  const [draft, setDraft] = useState<MlDraft>(emptyMlDraft);

  const update = <TKey extends keyof MlDraft>(key: TKey, value: MlDraft[TKey]) => {
    setDraft((current) => ({ ...current, [key]: value }));
  };

  const setLearnerParameter = (name: string, value: number) => {
    setDraft((current) => ({
      ...current,
      learnerParameters: { ...current.learnerParameters, [name]: value },
    }));
  };

  const setLabelParameter = (name: string, value: number) => {
    setDraft((current) => ({
      ...current,
      labelParameters: { ...current.labelParameters, [name]: value },
    }));
  };

  const clearLearnerParameter = (name: string) => {
    setDraft((current) => ({
      ...current,
      learnerParameters: Object.fromEntries(
        Object.entries(current.learnerParameters).filter(([one]) => one !== name),
      ),
    }));
  };

  const clearLabelParameter = (name: string) => {
    setDraft((current) => ({
      ...current,
      labelParameters: Object.fromEntries(
        Object.entries(current.labelParameters).filter(([one]) => one !== name),
      ),
    }));
  };

  return {
    draft,
    update,
    resetTo: setDraft,
    setLearnerParameter,
    setLabelParameter,
    clearLearnerParameter,
    clearLabelParameter,
  };
};

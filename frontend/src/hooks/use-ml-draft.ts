/**
 * The unsaved ML model strategy in front of the person.
 *
 * The draft lives here and is written only on Save, which is what makes "a
 * version is only runnable once a model has been confirmed for it" true: the
 * configuration a search scored cannot have changed underneath the model that
 * search produced. Switching tabs never loses what was typed, because the
 * draft outlives the tab.
 */
import { useState } from 'react';
import { DEFAULT_SPLIT_KEY, SPLIT_KEY, STRATEGY_KIND } from '@/constants/config';
import { DEFAULT_SEED } from '@/constants/copy-builder';
import type { CatalogEntry, StrategyVersion } from '@/types/domain';
import type {
  IndicatorSelection,
  MlStrategyConfig,
  ParameterChoices,
} from '@/types/strategy-config';

/**
 * Still a copy of the backend's `DiscretizerConfig` default, and still able to
 * drift. Left as it is because `bin_count` sits on a nested config object,
 * which the served defaults deliberately do not descend into: serving it is a
 * shape change rather than one more field.
 */
const DEFAULT_BIN_COUNT = 10;

const EMPTY_KEY = '';

/**
 * Where the ML kind's own config defaults travel: the strategy-kind catalog
 * entry's `extra`, keyed by the config field's wire name. Named rather than
 * inline because the reader below checks the shape in two steps.
 */
const EXTRA_CONFIG_DEFAULTS = 'config_defaults';
const CONFIG_MINIMUM_CONFIDENCE = 'minimum_confidence';
const CONFIG_MINIMUM_HOLDING_DAYS = 'minimum_holding_days';

/**
 * The parts of the saved configuration a new draft starts from, as the backend
 * resolves them.
 *
 * Deliberately not a constant in this file. The builder always sends
 * `minimum_confidence`, so a local copy of its default is what every
 * UI-created version would actually get - and a copy drifts silently from the
 * field it claims to mirror. The served value is the only one.
 */
export interface MlConfigDefaults {
  minimumConfidence: number;
  minimumHoldingDays: number;
}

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

export const emptyMlDraft = (defaults: MlConfigDefaults): MlDraft => ({
  seed: DEFAULT_SEED,
  allowShort: false,
  indicators: [],
  learnerKey: EMPTY_KEY,
  learnerParameters: {},
  labelBuilderKey: EMPTY_KEY,
  labelParameters: {},
  binCount: DEFAULT_BIN_COUNT,
  minimumConfidence: defaults.minimumConfidence,
  minimumHoldingDays: defaults.minimumHoldingDays,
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

const isFiniteNumber = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value);

const asNumber = (value: unknown, fallback: number): number =>
  isFiniteNumber(value) ? value : fallback;

/**
 * The ML kind's served config defaults, or `null` when the catalog has not
 * resolved or does not carry them. There is no fallback on purpose: a number
 * invented here would be the duplicate this reader exists to remove, so the
 * caller withholds the form instead of opening it on a guess.
 */
export const mlConfigDefaultsOf = (
  entries: readonly CatalogEntry[],
): MlConfigDefaults | null => {
  const served = entries.find((entry) => entry.key === STRATEGY_KIND.ml)?.extra[
    EXTRA_CONFIG_DEFAULTS
  ];
  if (!isRecord(served)) return null;
  const minimumConfidence = served[CONFIG_MINIMUM_CONFIDENCE];
  const minimumHoldingDays = served[CONFIG_MINIMUM_HOLDING_DAYS];
  return isFiniteNumber(minimumConfidence) && isFiniteNumber(minimumHoldingDays)
    ? { minimumConfidence, minimumHoldingDays }
    : null;
};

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
 * envelope is how it travels, and a draft only ever holds manual values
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
export const mlDraftFromVersion = (
  version: StrategyVersion,
  defaults: MlConfigDefaults,
): MlDraft => {
  const config = version.config;
  const empty = emptyMlDraft(defaults);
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
export const isMlDraftEdited = (
  draft: MlDraft,
  version: StrategyVersion | null,
  defaults: MlConfigDefaults,
): boolean =>
  JSON.stringify(draft) !==
  JSON.stringify(
    version === null ? emptyMlDraft(defaults) : mlDraftFromVersion(version, defaults),
  );

const parameterChoicesOf = (values: ParameterValues): ParameterChoices =>
  Object.fromEntries(
    Object.entries(values).map(([name, value]) => [name, { mode: 'manual' as const, value }]),
  );

/**
 * The config document the ML kind validates. `discretization` is sent only
 * when the chosen family reads states: the backend refuses a configuration
 * that names bins a family cannot use, and `isDiscretized` is the catalog's
 * own answer rather than a key written into this file.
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

export const useMlDraft = (defaults: MlConfigDefaults) => {
  const [draft, setDraft] = useState<MlDraft>(() => emptyMlDraft(defaults));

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

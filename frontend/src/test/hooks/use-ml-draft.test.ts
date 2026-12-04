/**
 * Where a new ML draft's minimum confidence comes from.
 *
 * It used to come from a constant in the hook that claimed to mirror the
 * backend's `MLStrategyConfig` default and did not: the two had drifted to
 * 0.55 against 0.7. Because the builder always sends `minimum_confidence`, the
 * frontend copy was what every UI-created version actually got, so changing the
 * backend default changed nothing a person could see.
 *
 * These tests pin the fix rather than the number: the draft has to track
 * whatever the strategy-kind catalog serves, which is only provable by serving
 * two different values and getting two different drafts.
 */
import { describe, expect, it } from 'vitest';
import {
  emptyMlDraft,
  mlConfigDefaultsOf,
  mlDraftFromVersion,
  type MlConfigDefaults,
} from '@/hooks/use-ml-draft';
import type { CatalogEntry, StrategyVersion } from '@/types/domain';

const BACKEND_MINIMUM_CONFIDENCE = 0.7;
const OTHER_MINIMUM_CONFIDENCE = 0.42;
const SAVED_MINIMUM_CONFIDENCE = 0.31;
const BACKEND_MINIMUM_HOLDING_DAYS = 5;

const entry = (key: string, extra: Record<string, unknown>): CatalogEntry => ({
  key,
  label: key,
  parameters: [],
  extra,
});

const mlKind = (extra: Record<string, unknown>): CatalogEntry => entry('ml', extra);

/** The catalog as the backend serves it: the ML kind beside another kind. */
const servedCatalog = (minimumConfidence: number): CatalogEntry[] => [
  entry('manual', { requires_training: false }),
  mlKind({
    requires_training: true,
    config_defaults: {
      minimum_confidence: minimumConfidence,
      minimum_holding_days: BACKEND_MINIMUM_HOLDING_DAYS,
      allow_short: false,
    },
  }),
];

/** The served defaults, or a failure: a test that guessed one would prove nothing. */
const servedDefaults = (minimumConfidence: number): MlConfigDefaults => {
  const defaults = mlConfigDefaultsOf(servedCatalog(minimumConfidence));
  if (defaults === null) throw new Error('the test catalog served no ML config defaults');
  return defaults;
};

const versionWith = (config: Record<string, unknown>): StrategyVersion => ({
  id: 1,
  strategy_id: 1,
  version_number: 1,
  config,
  resolved_parameters: {},
  seed: 7,
  allow_short: false,
  config_schema_version: 1,
  training_start: null,
  training_end: null,
  validation_start: null,
  validation_end: null,
  created_at: null,
});

describe('mlConfigDefaultsOf', () => {
  it('picks the ML kind by key, not whichever entry came first', () => {
    expect(mlConfigDefaultsOf(servedCatalog(BACKEND_MINIMUM_CONFIDENCE))).toEqual({
      minimumConfidence: BACKEND_MINIMUM_CONFIDENCE,
      minimumHoldingDays: BACKEND_MINIMUM_HOLDING_DAYS,
    });
  });

  it('is null before the catalog resolves, so no local number stands in', () => {
    expect(mlConfigDefaultsOf([])).toBeNull();
  });

  it('is null when the served entry carries no defaults object', () => {
    expect(mlConfigDefaultsOf([mlKind({ requires_training: true })])).toBeNull();
  });

  it('is null when the defaults object omits the confidence field', () => {
    expect(
      mlConfigDefaultsOf([mlKind({ config_defaults: { allow_short: false } })]),
    ).toBeNull();
  });
});

describe('emptyMlDraft', () => {
  it('starts at the served default', () => {
    expect(emptyMlDraft(servedDefaults(BACKEND_MINIMUM_CONFIDENCE)).minimumConfidence).toBe(
      BACKEND_MINIMUM_CONFIDENCE,
    );
  });

  it('tracks a different served value rather than a value baked in here', () => {
    expect(emptyMlDraft(servedDefaults(OTHER_MINIMUM_CONFIDENCE)).minimumConfidence).toBe(
      OTHER_MINIMUM_CONFIDENCE,
    );
  });
});

describe('mlDraftFromVersion', () => {
  it('keeps what the saved version stored', () => {
    const draft = mlDraftFromVersion(
      versionWith({ learner_key: 'tree', minimum_confidence: SAVED_MINIMUM_CONFIDENCE }),
      servedDefaults(BACKEND_MINIMUM_CONFIDENCE),
    );

    expect(draft.minimumConfidence).toBe(SAVED_MINIMUM_CONFIDENCE);
  });

  it('falls back to the served default for a version saved without the field', () => {
    const draft = mlDraftFromVersion(
      versionWith({ learner_key: 'tree' }),
      servedDefaults(BACKEND_MINIMUM_CONFIDENCE),
    );

    expect(draft.minimumConfidence).toBe(BACKEND_MINIMUM_CONFIDENCE);
  });
});

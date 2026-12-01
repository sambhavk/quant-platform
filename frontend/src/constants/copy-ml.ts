/**
 * Every sentence the ML model strategy builder shows (S-12.5).
 *
 * Kept beside `copy-builder.ts` rather than inside it: the ML screen carries
 * its own argument - that a version is only runnable once a model has been
 * confirmed for it - and a reader looking for one of those sentences should
 * find them all in one file.
 */
import { SPLIT_KEY } from './config';
import { RUN_PERIOD } from './copy-runs';

export const COPY_ML = {
  crumb: 'Strategies',
  lead: 'ML model strategy. A version is only runnable once a model has been confirmed for it, because confirming is what picks the model and unseals the test period. Editing any field below starts a new version, which has to be searched and confirmed on its own.',
  newVersionFrom: (versionNumber: number) => `New version from v${String(versionNumber)}`,
  newVersionFromNothing: 'Start a version',
  saveAs: (versionNumber: number) => `Save as v${String(versionNumber)}`,
  saveFirst: 'Save the strategy before building a model on it.',
  tabsLabel: 'Strategy sections',
  tabPeriods: 'Periods',
  tabData: 'Features and labels',
  tabLearner: 'Learner',
  tabSearch: 'Search',
  tabBacktest: 'Backtest',

  flow: {
    savedTitle: (versionNumber: number) => `v${String(versionNumber)} saved`,
    nothingSavedTitle: 'Nothing saved yet',
    nothingSavedDetail: 'save a version before searching it',
    searchTitle: (searchRunId: number) => `Search ${String(searchRunId)}`,
    searchDetail: (candidates: number) => `${String(candidates)} candidates scored`,
    searchRunningDetail: 'still scoring candidates',
    noSearchTitle: 'No search yet',
    noSearchDetail: 'a search is what scores candidates',
    modelTitle: 'Model confirmed',
    modelDetail: (learnerKey: string) => learnerKey,
    noModelTitle: 'No model confirmed',
    noModelDetail: 'confirming is what picks the model',
    runnableTitle: 'Runnable now',
    runnableDetail: 'test period unsealed',
    notRunnableTitle: 'Cannot run',
    notRunnableDetail: 'there is no model to backtest',
  },

  periods: {
    title: 'Periods',
    subtitle: 'Trading sessions, drawn to scale',
    firstSessionLabel: 'First session',
    lastSessionLabel: 'Last session',
    splitLabel: 'Split',
    trainingEndLabel: 'Training ends',
    validationEndLabel: 'Validation ends',
    customHint:
      'A custom split names the two boundaries itself; the purge gaps are still taken out around them.',
    needsRange: 'A first and a last session are both needed before the split can be drawn.',
    needsSymbol: 'This strategy has no ticker, so no session calendar can be read for it.',
    empty: 'No session calendar for this range yet.',
    trainingName: 'Training',
    validationName: 'Validation',
    testName: 'Test',
    purgeName: 'Purge',
    trainingLegend: 'every trial is fitted here',
    validationLegend: 'trials are scored here',
    testLegend: 'sealed until you confirm a model',
    purgeLegend: (sessions: number) => `${String(sessions)} sessions dropped at each boundary`,
    bandLabel: (name: string, sessions: string) => `${name} · ${sessions} sessions`,
    note: (sessions: string, symbol: string) =>
      `All ${sessions} sessions in this range are held for ${symbol}. The counts and the purge gaps are the server's own, read back from the session calendar.`,
  },

  features: {
    empty: 'No indicator registered.',
    registryHint:
      'Parameters are not editable here — an indicator has one configuration, and it lives in the registry.',
  },

  labels: {
    title: 'Labels',
    subtitle: 'What the learner is asked to predict',
    builderLabel: 'Label',
    note: 'The last sessions of every period have no label and are dropped. The purge gap covers them so a training label can never read a validation price.',
    signalTitle: 'From a prediction to a trade',
    signalSubtitle: 'When a prediction is acted on',
    minimumConfidenceLabel: 'Minimum confidence',
    minimumConfidenceHint: 'A weaker prediction than this is not traded.',
    minimumHoldingDaysLabel: 'Minimum holding days',
    minimumHoldingDaysHint: 'A position is not closed before it has been held this long.',
    signalNote:
      'These two and Allow short are part of the saved configuration rather than of a run, so changing one starts a new version like any other field.',
  },

  learner: {
    title: 'Learner',
    subtitle: 'The family and its fixed values',
    familyLabel: 'Family',
    seedLabel: 'Seed',
    seedHint: 'Same seed, same model, every time.',
    binCountLabel: 'Discretization bins',
    binCountEnabledHint:
      'This family reads states rather than values, so the bins are its own.',
    binCountDisabledHint:
      'Only a family that reads states needs them. Disabled for this family.',
    whyTitle: 'Why a search follows',
    whyHint:
      'These are the values a search varies. Leave them as they are and the Search tab offers a single trial; search them and these become the starting point rather than the answer.',
    whyNote:
      'Nothing on this tab is fitted. Saving the version records the configuration; the Search tab is where fitting happens.',
  },

  search: {
    title: (searchRunId: number) => `Search ${String(searchRunId)}`,
    subtitle: (learnerKey: string, objectiveKey: string) =>
      `${learnerKey} · scored on ${objectiveKey}`,
    newTitle: 'Search',
    newSubtitle: 'Nothing has been fitted for this version yet',
    methodLabel: 'Method',
    objectiveLabel: 'Score on',
    start: 'Start a search',
    startFor: (versionNumber: number) => `Start a search for v${String(versionNumber)}`,
    starting: 'Queueing…',
    needsVersion: 'Save a version before searching it.',
    trialsReadout: 'Trials',
    repeatsReadout: 'Repeats each',
    fitsReadout: 'Fits to run',
    running: 'running',
    scored: 'scored',
    progressLabel: (done: number, total: number) => `Trial ${String(done)} of ${String(total)}`,
    progressCounts: (done: number, total: number) => `trial ${String(done)} / ${String(total)}`,
    cancel: 'Cancel search',
    cancelling: 'Cancelling…',
    cancelOnlyThisSession:
      'A search started from this screen can be cancelled here; one started elsewhere is cancelled on the Jobs screen.',
    note: 'Every trial is fitted on the same features and the same bin edges, fitted on training rows only. Cancelling keeps the trials already scored.',
    empty: 'No search for this version yet.',
    confirm: 'Confirm a model',
    confirmHint:
      'Enabled once every trial has a score. This is the step that gives the version a model and unseals its test period.',
    confirmBlockedHint: 'Every trial needs a score before one of them can be confirmed.',
    jobsNote:
      'Searches for every strategy are listed together on the Jobs screen, which is where you watch a long one. The trials themselves belong to the version that asked for them, so they live here.',
  },

  trials: {
    title: 'Trials',
    subtitle: 'Mean of the repeats, best first',
    empty: 'No trial scored yet.',
    caption:
      'A trial names the hyperparameters it was fitted with, the mean of its repeats and the standard error of that mean.',
    columns: {
      trial: '#',
      score: 'Validation score',
      standardError: 'Std err',
      fitSeconds: 'Fit seconds',
      state: 'State',
    },
    state: {
      best: 'best',
      withinBand: (multiple: number) => `within ${String(multiple)} s.e.`,
      scored: 'scored',
      fitting: 'fitting',
      queued: 'queued',
    },
  },

  model: {
    title: 'Model in use',
    subtitle: (fittedOn: string) => `confirmed, fitted on ${fittedOn}`,
    missing: 'No model has been confirmed for this version.',
    validationScore: 'Validation score',
    trainedRows: 'Trained rows',
    artifact: 'Artifact',
    seedLabel: 'seed',
    hint: 'One model per strategy version. Searching again and confirming a different candidate supersedes this one and leaves the old runs pointing at the old artifact.',
  },

  run: {
    title: 'New run',
    subtitle: 'The model is fixed; only the period and the simulation settings are yours',
    periodLabel: 'Period',
    periodHint:
      'The periods come from this version. A custom range is not offered here — that is what a manual strategy is for.',
    periodOption: (name: string, start: string, end: string, sessions: number) =>
      `${name} · ${start} → ${end} · ${String(sessions)} sessions`,
    periodOptionRange: (name: string, start: string, end: string) =>
      `${name} · ${start} → ${end}`,
    noPeriods: 'This version stores no periods, so there is nothing to run.',
    cashLabel: 'Starting cash',
    costModelLabel: 'Cost model',
    sizerLabel: 'Position sizer',
    submit: 'Run backtest',
    submitting: 'Queueing…',
    ready: 'Queued as a backtest job against the confirmed artifact.',
    needsPeriod: 'A period is needed before the run can be queued.',
    queued: (jobId: number) =>
      `Queued as job ${String(jobId)}. It appears on the Runs screen when it finishes.`,
    modelNote:
      'The model is not a field here. It was decided once, on Confirm a model, and a run can only use what was decided.',
  },

  locked: {
    title: (versionNumber: number) => `v${String(versionNumber)} · not runnable`,
    subtitle: 'What this tab looks like before a model exists',
    warning: (versionNumber: number) =>
      `v${String(versionNumber)} has no model, so there is nothing to backtest. Run a search, then confirm one candidate; the test period stays sealed until you do.`,
    noVersionTitle: 'Not runnable',
    noVersionSubtitle: 'Nothing has been saved for this strategy yet',
    noVersionWarning:
      'Save a version before searching it. A search scores candidates for one saved version, and only a confirmed candidate makes that version runnable.',
  },

  runs: {
    title: 'Runs of this strategy',
    subtitle: 'a run names the version and the period it covered',
    empty: 'No run of this strategy yet.',
    caption:
      'A run names the version and the period it covered, so two Sharpes are never compared across different claims by accident.',
    compare: 'Compare these runs',
    columns: {
      run: 'Run',
      version: 'Version',
      period: 'Period',
      return: 'Return',
      sharpe: 'Sharpe',
      finished: 'Finished',
    },
  },

  splitLabels: {
    [SPLIT_KEY.sixtyTwentyTwenty]: '60 / 20 / 20',
    [SPLIT_KEY.seventyFifteenFifteen]: '70 / 15 / 15',
    [SPLIT_KEY.custom]: 'Custom dates',
  } as Record<string, string>,

  periodNames: {
    [RUN_PERIOD.training]: 'Training',
    [RUN_PERIOD.validation]: 'Validation',
    [RUN_PERIOD.test]: 'Test',
  } as Record<string, string>,
} as const;

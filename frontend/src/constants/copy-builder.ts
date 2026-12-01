/**
 * Every sentence the two builder screens show (S-12.4, S-12.5).
 *
 * Kept beside the screens that say them rather than in `copy.ts`, which holds
 * the strings shared across screens: the builders carry most of the prose in
 * the product and a reader looking for a sentence should find it in one file.
 */
export const COPY_BUILDER = {
  crumb: 'Strategies',
  versionLabel: (versionNumber: number) => `v${String(versionNumber)}`,
  manualLead:
    'A backtest always runs a saved version, never a draft, so the rules that produced a result can never have changed underneath it.',
  discardDraft: 'Discard draft',
  saveAs: (versionNumber: number) => `Save as v${String(versionNumber)}`,
  saveFirst: 'Save the strategy before building rules on it.',
  tabRules: 'Rules',
  tabBacktest: 'Backtest',
  tabsLabel: 'Strategy sections',

  flow: {
    stateDone: 'Done:',
    stateReady: 'Ready:',
    stateBlocked: 'Blocked:',
    savedTitle: (versionNumber: number) => `v${String(versionNumber)} saved`,
    nothingSavedTitle: 'Nothing saved yet',
    nothingSavedDetail: 'save a version to run it',
    runnableTitle: 'Runnable now',
    runnableDetail: 'nothing is fitted, so there is nothing to confirm',
    draftTitle: (versionNumber: number) => `v${String(versionNumber)} draft`,
    draftDetail: 'save it to run it',
  },

  basics: {
    title: 'Basics',
    subtitle:
      'A strategy is a name and a ticker; everything that can change belongs to a version',
    tickerPlaceholder: 'Pick a ticker you have opened',
    create: 'Create strategy',
    creating: 'Creating…',
    needsName: 'A name and a ticker are needed before the strategy can be created.',
    tickerEmpty: 'No ticker opened yet. Open one on the Tickers screen first.',
  },

  rules: {
    entryTitle: 'Entry rules',
    entrySubtitle: 'All must hold on the same session',
    shortEntryTitle: 'Short entry rules',
    shortEntrySubtitle: 'All must hold on the same session, in the opposite direction',
    exitTitle: 'Exit rules',
    exitSubtitle: 'Any one closes the position',
    addExit: 'Add exit rules',
    removeExit: 'Remove exit rules',
    addShortEntry: 'Add short entry rules',
    removeShortEntry: 'Remove short entry rules',
    columnLabel: 'Column',
    operatorLabel: 'Operator',
    thresholdLabel: 'Threshold',
    noColumns: 'Choose an indicator below before writing a rule on it.',
    operatorsEmpty: 'No rule operator is registered, so a rule cannot be written yet.',
    problemEmptyGroup:
      'A group with nothing in it cannot be saved. Add a condition or remove the group.',
    problemNegationChildren: 'A Not group holds exactly one condition.',
    problemIncompleteCondition: 'Every condition needs a column and an operator.',
    problemUnknownColumn: (column: string) =>
      `A rule reads ${column}, which this strategy no longer computes. Choose that indicator again or remove the rule.`,
    problemNodeCap: (cap: number) =>
      `One of these rule sets is over the ${String(cap)} node limit the server accepts.`,
    problemDepthCap: (cap: number) =>
      `One of these rule sets nests deeper than the ${String(cap)} levels the server accepts.`,
    cannotSave: 'Fix these before saving:',
    warmupNote: (sessions: number) =>
      `Warmup is the longest indicator in use: ${String(sessions)} sessions. Signals start on the session after it and orders fill at the next session's open.`,
    warmupUnknown: 'Warmup is decided by the longest indicator in use.',
  },

  indicators: {
    title: 'Indicator versions these rules use',
    subtitle: 'Frozen when this strategy version is saved',
    empty: 'No indicator registered.',
    chooseLabel: 'Indicators this strategy reads',
    warmupPrefix: 'warmup',
    adoptNote:
      'Saving adopts whatever configuration is active in the registry for each indicator, and the saved version is pinned to it from then on.',
    staleNote:
      'The saved version is pinned to configurations the registry has since replaced. Saving the draft adopts the active ones, and the thresholds above may need rewriting.',
    openIndicator: (label: string) => `Open ${label}`,
  },

  run: {
    title: 'New run',
    subtitle: 'Runs a saved version over a range you pick',
    versionLabel: 'Version to run',
    versionHint: 'The draft in Rules is not in this list until you save it.',
    noVersions: 'Save a version before running a backtest.',
    fromLabel: 'From',
    toLabel: 'To',
    cashLabel: 'Starting cash',
    costModelLabel: 'Cost model',
    sizerLabel: 'Position sizer',
    fractionLabel: 'Fraction',
    submit: 'Run backtest',
    submitting: 'Queueing…',
    queued: (jobId: number) =>
      `Queued as job ${String(jobId)}. It appears on the Runs screen when it finishes.`,
    missingVersion: 'a saved version',
    missingRange: 'a from and a to date',
    missingOrderedRange: 'a from date on or before the to date',
    missingCash: 'starting cash above zero',
    missingCostModel: 'a cost model',
    missingSizer: 'a position sizer',
    missingBenchmark: 'a benchmark policy',
    needs: (missing: readonly string[]) => `Still needed: ${missing.join(', ')}.`,
    readyHint: 'Queued as a backtest job against the version you picked.',
    planUnknown: 'How much of this range is stored is not known yet.',
    planPrefix: 'sessions in this range,',
    planHeld: 'all of them already stored.',
    planMissing: (missing: number, fetchStart: string) =>
      `${String(missing)} of them not held yet. They are fetched before the run starts, reaching back to ${fetchStart} for warmup.`,
    runsTitle: 'Runs of this strategy',
    runsSubtitle: 'the range is part of the run, not the strategy',
    runsEmpty: 'No run of this strategy yet.',
    compare: 'Compare these runs',
    columns: {
      run: 'Run',
      version: 'Version',
      range: 'Range',
      period: 'Period',
      return: 'Return',
      sharpe: 'Sharpe',
      finished: 'Finished',
    },
  },
} as const;

/** The whole-rupee cash a run form starts at, which the person types over. */
export const DEFAULT_STARTING_CAPITAL = 100_000;

/**
 * The fraction of capital a new run proposes. It mirrors the backend's own
 * `default_capital_fraction`: at 1.0 the first trade cannot pay its own costs,
 * so a run submitted with the sizer's bare default refuses itself.
 *
 * Half rather than most of the account, because the share count is fixed from
 * the first bar of the window: a position entered later is bought at whatever
 * the price has become, and at 0.95 the first rise of about 5% already costs
 * more cash than the account holds. The run is then refused outright, so the
 * fraction is what buys room for the price to move.
 */
export const DEFAULT_CAPITAL_FRACTION = 0.5;

/** The seed a new strategy starts at, so a run is reproducible by default. */
export const DEFAULT_SEED = 1337;

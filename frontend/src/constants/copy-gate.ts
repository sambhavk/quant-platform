/**
 * Every sentence the model-confirmation gate says (S-12.10, S-25.2).
 *
 * Kept beside the screen rather than in `copy.ts` because the gate is the one
 * irreversible step in the product: the wording that says what confirming
 * does, and what it unseals, should be readable in one file.
 */
export const COPY_GATE = {
  crumb: 'Strategies',
  searchCrumb: (searchRunId: number): string => `Search ${String(searchRunId)}`,
  title: 'Confirm a model',
  lead: 'A search only scores candidates; this is where one of them becomes the version’s model. Confirming refits it on training plus validation, writes the artifact, and unseals the test period — after which the version’s Backtest tab works and not before.',

  missingIds: 'This gate needs both a strategy and a search in its address.',
  strategyEmpty: 'That strategy is not there any more.',
  searchEmpty: 'This search has no scored trial to confirm yet.',
  versionUnknown: 'the version this search ran on',

  dialogTitle: (strategyName: string, versionLabel: string): string =>
    `Confirm the model for ${strategyName} ${versionLabel}`,
  versionLabel: (versionNumber: number): string => `v${String(versionNumber)}`,
  dialogSubtitle: (
    searchRunId: number,
    state: string,
    candidateCount: number,
    objectiveKey: string,
  ): string =>
    `Search ${String(searchRunId)} ${state} · ${String(candidateCount)} ${candidateCount === 1 ? 'candidate' : 'candidates'} · scored on ${objectiveKey}`,
  stateScoring: 'still scoring',
  stateFinished: 'finished',

  bandLead: (
    candidateCount: number,
    standardErrorMultiple: number,
    validationWindow: string,
  ): string =>
    `${candidateCount === 1 ? 'One candidate is' : `${String(candidateCount)} candidates are`} within ${String(standardErrorMultiple)} standard errors of the best score, so the difference between them is not measurable on the validation sessions ${validationWindow}. Pick one.`,
  candidatesLabel: 'Candidates inside the band',
  noCandidates:
    'No trial of this search is inside the band yet, so there is nothing to pick. Enter values by hand or keep searching.',

  why: {
    recommended: 'Highest validation score. Recommended.',
    highest: 'Highest validation score.',
    withinBand: (standardErrorMultiple: number): string =>
      `Within ${String(standardErrorMultiple)} s.e.`,
    costsMore: (percentMore: string): string => `Costs ${percentMore} more to fit.`,
    widestSpread: (repeatCount: number): string =>
      `Widest spread across the ${String(repeatCount)} validation repeats.`,
  },

  manual: {
    label: 'Enter values by hand',
    why: 'Records the choice as manual, outside the search.',
    score: '—',
    specsEmpty:
      'The learner this search used declares no parameter, so there is nothing to enter by hand.',
    invalid: 'Every value entered by hand must be a number before this can be confirmed.',
  },

  fittedOn: {
    label: 'Refit on',
    trainingAndValidation: (window: string): string => `Training + validation (${window})`,
    trainingOnly: (window: string): string => `Training only (${window})`,
  },

  testWindow: {
    lastSessionLabel: 'Test period ends',
    lastSessionHint: 'the last session the first backtest covers',
    resolved: (window: string, sessions: number): string =>
      `Test period ${window} · ${String(sessions)} sessions. It starts the purge gap after validation ends, which the server counts on the exchange calendar.`,
    unresolved:
      'Name a last session to settle the test window. Confirming runs the first backtest over it, so it has to be known before this can be confirmed.',
  },

  seal: {
    known: (versionLabel: string, testWindow: string): string =>
      `After this, the test period ${testWindow} is readable for ${versionLabel} and the first backtest over it is queued for you. To score another candidate honestly, save a new version — the test period does not reset.`,
    unknown: (versionLabel: string): string =>
      `After this, the test period is unsealed for ${versionLabel} and the first backtest over it is queued for you. Its dates are not in what this screen reads, so they are not named here. To score another candidate honestly, save a new version — the test period does not reset.`,
  },

  scoringHint:
    'This search is still scoring, so there is nothing to confirm yet. The candidates settle once every trial has a score.',
  abandonedEarly:
    'This search abandoned itself early: it stopped before every candidate was scored, so the band below is over fewer trials than it planned.',

  recordedAs: 'Recorded as',
  selectionModeKey: (mode: string): string => `selection_mode: ${mode}`,

  keepSearching: 'Keep searching',
  confirm: 'Confirm, refit and run the test period',
  confirming: 'Confirming…',
  queued: (jobId: number): string =>
    `Confirmed. Job ${String(jobId)} is refitting the model and running the test period.`,
} as const;

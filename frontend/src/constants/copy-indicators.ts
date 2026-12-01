/**
 * The copy the two indicator screens need beyond `COPY.indicators` (S-12.4).
 *
 * A separate module rather than an edit to `copy.ts`, which is shared: this one
 * holds only what the registry list and the indicator detail say.
 */
export const COPY_INDICATORS = {
  registryTitle: 'Registry',
  registrySubtitle: 'open one to read what it means and change its parameters',
  columns: {
    reads: 'What it reads',
    plotsOn: 'Plots on',
    pinnedBy: 'Pinned by',
    changed: 'Changed',
    parameters: 'Parameters',
    saved: 'Saved',
    state: 'State',
    strategyVersion: 'Strategy version',
    kind: 'Kind',
    uses: 'Uses',
    action: '',
  },
  registryCaption:
    'Pinned by counts strategy versions still using an older configuration of that indicator.',
  stalePins: (indicatorCount: number): string =>
    `${String(indicatorCount)} ${indicatorCount === 1 ? 'indicator has' : 'indicators have'} strategies pinned to an older configuration. Those strategies keep the parameters they were built with and do not change when a new version is made active. Open one to see which.`,

  breadcrumb: 'Indicators',
  plotAction: 'Plot on a ticker',
  saveAsVersion: (versionNumber: number): string =>
    `Save as v${String(versionNumber)} and make active`,
  saving: 'Saving…',
  tabsLabel: (indicatorLabel: string): string => `${indicatorLabel} sections`,
  tabs: {
    overview: 'Overview',
    parameters: 'Parameters',
    versions: 'Versions',
    strategies: 'Strategies',
  },
  overview: {
    activeVersion: 'Active version',
    warmup: 'Warmup',
    warmupUnit: 'sessions',
    reads: 'Reads',
    output: 'Output',
    plotsOn: 'Plots on',
    notesTitle: 'What it signals',
    notesSubtitle: 'Your notes. Saved with the version.',
    readingLabel: 'Reading',
    caveatLabel: 'Caveat',
  },
  /**
   * The axes the registry can declare, as a person reads them. A key with no
   * entry prints as itself, because registering a third axis must not need a
   * frontend change (R-18).
   */
  axisLabel: {
    price: 'The price axis',
    oscillator: 'Its own axis',
  } as Record<string, string>,
  parameters: {
    title: 'Parameters',
    subtitle: 'Editing these creates a new version',
    plotAxisLabel: 'Plots on',
    plotAxisHint: 'Where this layer is drawn when it is added to a ticker plot.',
    warmupNote:
      'Warmup is decided by these parameters: the opening sessions of any span have no value and are dropped. A longer window shortens every usable history by the same amount, and extends how far back a plot or run has to fetch.',
    sealNote: (versionNumber: number): string =>
      `Saving creates v${String(versionNumber)} and makes it active. Strategies pinned to an older version do not change and their past runs stay valid.`,
    unchangedNote:
      'Nothing is changed yet. Every parameter shows what the active version holds; saving would write the same values as a new version.',
    revertToSaved: 'Back to the saved value',
    bounds: (minimum: number | null, maximum: number | null): string => {
      if (minimum !== null && maximum !== null) {
        return `${String(minimum)} … ${String(maximum)}.`;
      }
      if (minimum !== null) return `At least ${String(minimum)}.`;
      if (maximum !== null) return `At most ${String(maximum)}.`;
      return '';
    },
    belowMinimum: (minimum: number): string => `Must be at least ${String(minimum)}.`,
    aboveMaximum: (maximum: number): string => `Must be at most ${String(maximum)}.`,
    notANumber: 'Must be a number.',
    notAWholeNumber: 'Must be a whole number.',
    notAllowed: 'Must be one of the allowed values.',
    defaultIs: (defaultValue: number | string): string => `Default ${String(defaultValue)}.`,
  },
  versions: {
    title: 'Versions',
    subtitle: 'One active at a time',
    caption: 'A version with nothing pinned to it can be deleted. One that is in use cannot.',
    deleteAction: 'Delete',
    deleting: 'Deleting…',
    /** A row's own name, because every row's button reads "Delete" otherwise. */
    deleteVersionLabel: (versionNumber: number): string =>
      `Delete v${String(versionNumber)} of this indicator`,
    confirmDelete: 'Delete it',
    deleteSubject: (versionNumber: number): string => `v${String(versionNumber)}`,
    empty: 'No version saved yet.',
  },
  strategies: {
    title: 'Strategies using this indicator',
    subtitle: 'Each keeps the version it was built with',
    caption: 'To move one onto the active version, open it and save a new strategy version.',
    empty: 'No strategy pins this indicator yet.',
  },
  detailEmpty: 'That indicator is not in the registry.',
  versionLabel: (versionNumber: number): string => `v${String(versionNumber)}`,
  versionWithParameters: (versionNumber: number, parameters: string): string =>
    `v${String(versionNumber)} · ${parameters}`,
  catalogLoading: 'Loading…',
  catalogEmpty: 'Nothing registered',
} as const;

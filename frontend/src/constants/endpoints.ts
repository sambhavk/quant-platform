/**
 * Every path the frontend calls, in one place.
 *
 * The templates take ids rather than being built by string concatenation at
 * the call site, so a path appears once and a rename is one edit.
 */
export const ENDPOINTS = {
  /** Outside the API prefix: a liveness probe that needed the data router
   * would answer for the router rather than for the process. */
  health: '/health',

  symbols: '/symbols',
  symbolResolve: '/symbols/resolve',
  symbolById: (symbolId: number) => `/symbols/${String(symbolId)}`,

  bars: '/market-data/bars',
  barFetchPlan: '/market-data/plan',
  periodSet: '/market-data/periods',
  marketDataSync: '/market-data/sync',

  catalog: (registry: string) => `/catalog/${registry}`,
  catalogIndicatorPreview: '/catalog/indicators/preview',

  indicators: '/indicators',
  indicatorByKey: (indicatorKey: string) => `/indicators/${indicatorKey}`,
  indicatorVersions: (indicatorKey: string) => `/indicators/${indicatorKey}/versions`,
  indicatorVersionByNumber: (indicatorKey: string, versionNumber: number) =>
    `/indicators/${indicatorKey}/versions/${String(versionNumber)}`,
  indicatorStrategies: (indicatorKey: string) => `/indicators/${indicatorKey}/strategies`,

  strategies: '/strategies',
  strategyById: (strategyId: number) => `/strategies/${String(strategyId)}`,
  strategyArchive: (strategyId: number) => `/strategies/${String(strategyId)}/archive`,
  strategyVersions: (strategyId: number) => `/strategies/${String(strategyId)}/versions`,
  strategyVersionSearch: (strategyId: number, versionId: number) =>
    `/strategies/${String(strategyId)}/versions/${String(versionId)}/search`,
  strategyVersionFit: (strategyId: number, versionId: number) =>
    `/strategies/${String(strategyId)}/versions/${String(versionId)}/fit`,
  strategyVersionModel: (strategyId: number, versionId: number) =>
    `/strategies/${String(strategyId)}/versions/${String(versionId)}/model`,
  strategyVersionLabelPreview: (strategyId: number, versionId: number) =>
    `/strategies/${String(strategyId)}/versions/${String(versionId)}/label-preview`,

  searches: '/searches',
  searchById: (searchRunId: number) => `/searches/${String(searchRunId)}`,

  runs: '/runs',
  runById: (runId: number) => `/runs/${String(runId)}`,
  runEquityCurve: (runId: number) => `/runs/${String(runId)}/equity-curve`,
  runTrades: (runId: number) => `/runs/${String(runId)}/trades`,
  runExport: (runId: number) => `/runs/${String(runId)}/export`,
  runCompare: '/runs/compare',

  jobs: '/jobs',
  jobById: (jobId: number) => `/jobs/${String(jobId)}`,
  jobCancel: (jobId: number) => `/jobs/${String(jobId)}/cancel`,
  jobRetry: (jobId: number) => `/jobs/${String(jobId)}/retry`,

  systemArtifacts: '/system/artifacts',
  systemArtifactsCheck: '/system/artifacts/check',
  systemArtifactOrphans: '/system/artifacts/orphans',
  systemRegistryConsistency: '/system/registry-consistency',
  systemBars: '/system/bars',
} as const;

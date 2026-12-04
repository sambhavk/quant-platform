/**
 * Values the whole app reads and no component owns.
 *
 * The API base is a same-origin prefix because the dev server proxies it and
 * the platform is local-only: there is no authentication, so nothing should be
 * reachable cross-origin.
 */
export const API_PREFIX = '/api';

/** A job's progress is a fraction of one, which is what its bar reports. */
export const PROGRESS_FRACTION_MINIMUM = 0;
export const PROGRESS_FRACTION_MAXIMUM = 1;

/** What `GET /health` says when the process and its database are both up. */
export const HEALTH_STATUS_OK = 'ok';

/** How often a non-terminal job is re-read while it runs. */
export const JOB_POLL_INTERVAL_MS = 1_500;

/** How long a list answer is reused before it is read again. */
export const LIST_STALE_TIME_MS = 10_000;

/** The page size every table asks for. */
export const DEFAULT_PAGE_SIZE = 50;

/**
 * An empty list's length, and the starting point of a count: the length check
 * every `AsyncSection` empty state makes, written the same way everywhere.
 */
export const NO_ITEMS = 0;

/** The offset of a list's first page, and the floor a Previous press stops at. */
export const FIRST_PAGE_OFFSET = 0;

/**
 * Every status a job can hold, mirroring the backend's own set, and the three
 * it never leaves. One declaration, because a screen that knew only four of
 * them would print a raw key for the fifth.
 */
export const JOB_STATUS_KEY = {
  queued: 'queued',
  running: 'running',
  succeeded: 'succeeded',
  failed: 'failed',
  cancelled: 'cancelled',
} as const;

export const TERMINAL_JOB_STATUSES = [
  JOB_STATUS_KEY.succeeded,
  JOB_STATUS_KEY.failed,
  JOB_STATUS_KEY.cancelled,
] as const;

/** The maximum runs the Compare screen will put on one axis. */
export const MAX_COMPARISON_RUNS = 4;

/** One curve is not a comparison, so Compare asks for two before it plots. */
export const MIN_COMPARISON_RUNS = 2;

/** The two kinds a strategy can be, mirroring the backend's set. */
export const STRATEGY_KIND = {
  manual: 'manual',
  ml: 'ml',
} as const;

/** The states an indicator configuration can be in, mirroring the backend's set. */
export const INDICATOR_CONFIG_STATE_ACTIVE = 'active';
export const INDICATOR_CONFIG_STATE_IN_USE = 'in_use';
export const INDICATOR_CONFIG_STATE_RETIRED = 'retired';

/** The parameter kinds a catalog entry declares, mirroring the backend's set. */
export const PARAMETER_KIND_INT = 'int';
export const PARAMETER_KIND_FLOAT = 'float';
export const PARAMETER_KIND_ENUM = 'enum';

/** The step a number input offers per kind: a count is whole, a ratio is not. */
export const PARAMETER_STEP_INT = 1;
export const PARAMETER_STEP_FLOAT = 0.1;

/** Rows beyond which a two-parameter search also draws a heatmap. */
export const TRIAL_TABLE_HEATMAP_THRESHOLD = 8;

/**
 * The ML builder's tabs.
 *
 * Here rather than in the screen that draws them, because a link from
 * elsewhere has to be able to name one: leaving the gate returns to the Search
 * tab, which is the tab the search was started from, and a route cannot carry
 * a constant that lives inside a component.
 */
export const ML_TAB = {
  periods: 'ml-periods',
  data: 'ml-data',
  learner: 'ml-learner',
  search: 'ml-search',
  backtest: 'ml-backtest',
} as const;

export const ML_TABS = [
  ML_TAB.periods,
  ML_TAB.data,
  ML_TAB.learner,
  ML_TAB.search,
  ML_TAB.backtest,
] as const;

/** Which tab a link to the builder opens on. */
export const ML_TAB_PARAM = 'tab';

/**
 * The split presets the Periods tab offers, mirroring the backend's own
 * `SPLIT_KEYS`. They are a constant table there rather than a registry,
 * because a preset carries no behaviour, so there is no catalog to read them
 * from and they are mirrored here instead.
 */
export const SPLIT_KEY = {
  sixtyTwentyTwenty: '60_20_20',
  seventyFifteenFifteen: '70_15_15',
  custom: 'custom',
} as const;

export const SPLIT_KEYS = [
  SPLIT_KEY.sixtyTwentyTwenty,
  SPLIT_KEY.seventyFifteenFifteen,
  SPLIT_KEY.custom,
] as const;

export const DEFAULT_SPLIT_KEY = SPLIT_KEY.sixtyTwentyTwenty;

/**
 * The `extra` field a learner catalog entry sets when its family reads states
 * rather than values, which is the only thing that makes a discretization
 * configuration meaningful. Read by name so a family registered later needs no
 * change here.
 */
export const LEARNER_EXTRA_REQUIRES_DISCRETIZATION = 'requires_discretized_features';

/** The status a read answers with when the thing it names does not exist. */
export const HTTP_STATUS_NOT_FOUND = 404;

/** The spans a confirmation can refit on, mirroring the backend's check. */
export const FITTED_ON_TRAINING_AND_VALIDATION = 'training_and_validation';
export const FITTED_ON_TRAINING = 'training';

/** How a confirmation is recorded, mirroring the backend's own set. */
export const SELECTION_MODE_RECOMMENDED = 'recommended';
export const SELECTION_MODE_WITHIN_BAND = 'within_band';
export const SELECTION_MODE_MANUAL = 'manual';

/** The one mode a hand-entered hyperparameter is sent under. */
export const PARAMETER_MODE_MANUAL = 'manual';

/**
 * The gate's radio value for "enter values by hand": no trial id, and no trial
 * id can be negative, so it can never collide with one.
 */
export const MANUAL_CANDIDATE = -1;

/** The learner registry the gate reads its hand-entry parameters from. */
export const CATALOG_LEARNERS = 'learners';

/**
 * The names the forward-return label builder declares its parameters under,
 * mirroring the backend's own. The Labels panel renders those parameters from
 * the catalog, so the two it prints a resolved threshold beside are matched by
 * name rather than by position in that list.
 */
export const LABEL_PARAMETER_NAME = {
  forwardDays: 'forward_days',
  buyQuantile: 'buy_quantile',
  sellQuantile: 'sell_quantile',
} as const;

/** The two label parameters a resolved threshold is printed under. */
export const QUANTILE_PARAMETER_NAMES: readonly string[] = [
  LABEL_PARAMETER_NAME.buyQuantile,
  LABEL_PARAMETER_NAME.sellQuantile,
];

/**
 * How long a typed label parameter settles before the resolved thresholds are
 * read again. A quantile is typed digit by digit, and a request per keystroke
 * would ask the server to quantile the training returns three times to answer
 * about `0.67`.
 */
export const LABEL_PREVIEW_DEBOUNCE_MS = 400;

/**
 * How a figure is written.
 *
 * One module, because the same number must read the same way on every screen:
 * a return is a signed percentage, a Sharpe is two decimals, a size is binary.
 * Gain and loss carry a sign as well as a colour, so colour is never the only
 * signal.
 */
const PERCENT_SCALE = 100;
const RATIO_DIGITS = 2;
const PERCENT_DIGITS = 2;
const BYTES_BASE = 1024;
const BYTE_UNITS = ['B', 'KiB', 'MiB', 'GiB'] as const;
const MISSING = '—';
const DATE_SEPARATOR = ' → ';
const PARAMETER_SEPARATOR = ', ';
const NAME_SEPARATORS = /[_-]+/g;
const NAME_SEPARATOR = ' ';
const DIGEST_HEAD = 4;
const DIGEST_TAIL = 4;
const DIGEST_ELISION = '…';
const ERROR_MARGIN_DIGITS = 3;
const PLUS_MINUS = '± ';
const MONEY_DIGITS = 2;
const MULTIPLE_DIGITS = 2;
const MULTIPLE_SUFFIX = 'x';

export const formatRatio = (value: number | null | undefined): string =>
  value === null || value === undefined ? MISSING : value.toFixed(RATIO_DIGITS);

export const formatSignedPercent = (value: number | null | undefined): string => {
  if (value === null || value === undefined) return MISSING;
  const percent = value * PERCENT_SCALE;
  const sign = percent > 0 ? '+' : percent < 0 ? '−' : '';
  return `${sign}${Math.abs(percent).toFixed(PERCENT_DIGITS)}%`;
};

export const formatPercent = (value: number | null | undefined): string =>
  value === null || value === undefined
    ? MISSING
    : `${(value * PERCENT_SCALE).toFixed(PERCENT_DIGITS)}%`;

/** A relative cost as a sentence reads it: `65%`, never `65.00%`. */
export const formatWholePercent = (value: number | null | undefined): string =>
  value === null || value === undefined
    ? MISSING
    : `${String(Math.round(value * PERCENT_SCALE))}%`;

/** A standard error beside the score it qualifies: `± 0.061`. */
export const formatErrorMargin = (value: number | null | undefined): string =>
  value === null || value === undefined
    ? MISSING
    : `${PLUS_MINUS}${value.toFixed(ERROR_MARGIN_DIGITS)}`;

/**
 * An amount of cash: grouped, with the cents kept. A final value or a cost
 * printed by `formatCount` would round to the rupee, which hides exactly the
 * difference a cost model is there to show. The currency is named by the
 * surrounding caption rather than a symbol, because a run's currency is the
 * exchange's, not the frontend's.
 */
export const formatMoney = (
  value: number | null | undefined,
  digits: number = MONEY_DIGITS,
): string =>
  value === null || value === undefined
    ? MISSING
    : value.toLocaleString(undefined, {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      });

/**
 * A figure that counts equity over again: `2.00x`.
 *
 * Turnover is a multiple of the run's own mean equity, not a percentage and
 * not a ratio of two unlike things, so it carries the multiplier mark and
 * would be misread without it.
 */
export const formatMultiple = (value: number | null | undefined): string =>
  value === null || value === undefined
    ? MISSING
    : `${value.toFixed(MULTIPLE_DIGITS)}${MULTIPLE_SUFFIX}`;

export const formatCount = (value: number | null | undefined): string =>
  value === null || value === undefined ? MISSING : value.toLocaleString();

export const formatBytes = (value: number | null | undefined): string => {
  if (value === null || value === undefined) return MISSING;
  let size = value;
  let unit = 0;
  while (size >= BYTES_BASE && unit < BYTE_UNITS.length - 1) {
    size /= BYTES_BASE;
    unit += 1;
  }
  return `${size.toFixed(unit === 0 ? 0 : 1)} ${BYTE_UNITS[unit] ?? 'B'}`;
};

export const formatDate = (value: string | null | undefined): string => value ?? MISSING;

export const formatRange = (start: string | null, end: string | null): string =>
  start === null || end === null ? MISSING : `${start}${DATE_SEPARATOR}${end}`;

/** An instant as the dense tables show it: month-day and the clock. */
export const formatMoment = (value: string | null | undefined): string => {
  if (value === null || value === undefined) return MISSING;
  const moment = new Date(value);
  if (Number.isNaN(moment.getTime())) return MISSING;
  const month = String(moment.getMonth() + 1).padStart(2, '0');
  const day = String(moment.getDate()).padStart(2, '0');
  const hours = String(moment.getHours()).padStart(2, '0');
  const minutes = String(moment.getMinutes()).padStart(2, '0');
  return `${month}-${day} ${hours}:${minutes}`;
};

/**
 * A parameter map as the dense tables print it: `window 20, deviations 2.0`.
 *
 * The server sends `{name: value}` with the value typed by the parameter's own
 * kind, so nothing here knows which indicator it is reading.
 */
export const formatParameterMap = (parameters: Record<string, unknown>): string => {
  const written = Object.entries(parameters).map(([name, value]) => `${name} ${String(value)}`);
  return written.length === 0 ? MISSING : written.join(PARAMETER_SEPARATOR);
};

/**
 * A machine key as a person reads it: `leaf_size` becomes `leaf size`.
 *
 * No human label for a hyperparameter reaches the frontend, so the key itself
 * is shown with its separators opened out. One function, because the same name
 * must be written the same way in a configuration block and in the header of
 * the table under it.
 */
export const formatMachineName = (name: string): string =>
  name.replace(NAME_SEPARATORS, NAME_SEPARATOR);

/**
 * A content digest as the dense panels print it: `4f2a…c81d`.
 *
 * The whole 64 characters identify the artifact and the first and last few
 * are what a person compares by eye, so the middle is elided rather than the
 * tail being cut off.
 */
export const formatDigest = (value: string | null | undefined): string => {
  if (value === null || value === undefined || value === '') return MISSING;
  if (value.length <= DIGEST_HEAD + DIGEST_TAIL) return value;
  return `${value.slice(0, DIGEST_HEAD)}${DIGEST_ELISION}${value.slice(-DIGEST_TAIL)}`;
};

export const MISSING_VALUE = MISSING;

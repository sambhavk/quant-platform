/**
 * `ERR_PERIOD_NOT_TRADING_DAY`, read as a message for the field that caused it.
 *
 * The refusal already names the boundary it means, so the Periods tab can mark
 * the offending date input instead of showing only the generic error card: a
 * person who typed a Saturday was told nothing but a code, and read it as a
 * missing calendar on a screen that said every session was stored.
 *
 * Everything in `details` is optional at the type level, because the envelope
 * is a free-form document: each key is narrowed rather than cast, and an
 * unrecognised bound (the validator path also refuses `start_date` and
 * `end_date`, which this screen does not offer) leaves the card as the only
 * signal rather than failing.
 */
import { COPY_ML } from './copy-ml';
import { ApiError } from '@/services/api-error';

export const ERR_PERIOD_NOT_TRADING_DAY = 'ERR_PERIOD_NOT_TRADING_DAY';

/** The keys the refusal's `details` document carries. */
const DETAIL_KEY = {
  bound: 'bound',
  date: 'date',
  reason: 'reason',
  nearestSession: 'nearest_session',
} as const;

/** Why the boundary was refused, which decides which of the two messages fits. */
const REFUSAL_REASON = {
  notATradingSession: 'not_a_trading_session',
  outsideTheWindow: 'outside_the_window',
} as const;

/** The two boundaries a custom split names, as the server spells them. */
const PERIOD_BOUND = {
  trainingEnd: 'training_end',
  validationEnd: 'validation_end',
} as const;

/** Which of the tab's two date inputs a refused boundary belongs to. */
export const PERIOD_BOUND_FIELD = {
  trainingEnd: 'trainingEnd',
  validationEnd: 'validationEnd',
} as const;

export type PeriodBoundField = (typeof PERIOD_BOUND_FIELD)[keyof typeof PERIOD_BOUND_FIELD];

interface PeriodBoundSpec {
  readonly wireKey: string;
  readonly field: PeriodBoundField;
  /** The field's own label, so the message never prints the wire key. */
  readonly label: string;
}

const PERIOD_BOUND_SPECS: readonly PeriodBoundSpec[] = [
  {
    wireKey: PERIOD_BOUND.trainingEnd,
    field: PERIOD_BOUND_FIELD.trainingEnd,
    label: COPY_ML.periods.trainingEndLabel,
  },
  {
    wireKey: PERIOD_BOUND.validationEnd,
    field: PERIOD_BOUND_FIELD.validationEnd,
    label: COPY_ML.periods.validationEndLabel,
  },
];

/** A message per date input, each undefined when that input is not the cause. */
export interface PeriodBoundMessages {
  readonly trainingEnd: string | undefined;
  readonly validationEnd: string | undefined;
}

const NO_BOUND_MESSAGES: PeriodBoundMessages = {
  trainingEnd: undefined,
  validationEnd: undefined,
};

const EMPTY_DETAIL = '';

const textDetail = (details: Record<string, unknown>, key: string): string | null => {
  const value = details[key];
  return typeof value === 'string' && value !== EMPTY_DETAIL ? value : null;
};

const messageOf = (
  spec: PeriodBoundSpec,
  date: string,
  reason: string | null,
  nearestSession: string | null,
): string | null => {
  if (reason === REFUSAL_REASON.notATradingSession && nearestSession !== null) {
    return COPY_ML.periods.boundNotASession(spec.label, date, nearestSession);
  }
  if (reason === REFUSAL_REASON.outsideTheWindow) {
    return COPY_ML.periods.boundOutsideWindow(spec.label, date);
  }
  return null;
};

/**
 * The field-level messages a failed period-set preview carries, or none for any
 * other failure.
 */
export const periodBoundMessagesOf = (error: unknown): PeriodBoundMessages => {
  if (!(error instanceof ApiError) || error.code !== ERR_PERIOD_NOT_TRADING_DAY) {
    return NO_BOUND_MESSAGES;
  }
  const bound = textDetail(error.details, DETAIL_KEY.bound);
  const date = textDetail(error.details, DETAIL_KEY.date);
  if (bound === null || date === null) return NO_BOUND_MESSAGES;
  const spec = PERIOD_BOUND_SPECS.find((one) => one.wireKey === bound);
  if (spec === undefined) return NO_BOUND_MESSAGES;
  const message = messageOf(
    spec,
    date,
    textDetail(error.details, DETAIL_KEY.reason),
    textDetail(error.details, DETAIL_KEY.nearestSession),
  );
  if (message === null) return NO_BOUND_MESSAGES;
  return {
    trainingEnd: spec.field === PERIOD_BOUND_FIELD.trainingEnd ? message : undefined,
    validationEnd: spec.field === PERIOD_BOUND_FIELD.validationEnd ? message : undefined,
  };
};

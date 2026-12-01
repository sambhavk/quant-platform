/**
 * The one error type the whole app catches (S-8.1).
 *
 * Every refusal from the backend carries an `error_code`, a `message` and
 * `details`. Keeping them on the error means an error state can show the code
 * the person can search for, rather than a transport message that says only
 * that something went wrong.
 */
import type { ApiErrorBody } from '@/types/domain';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(status: number, body: ApiErrorBody) {
    super(body.message);
    this.name = 'ApiError';
    this.status = status;
    this.code = body.error_code;
    this.details = body.details ?? {};
  }
}

const TRANSPORT_STATUS = 0;
const TRANSPORT_CODE = 'ERR_NETWORK';

export const transportError = (reason: unknown): ApiError =>
  new ApiError(TRANSPORT_STATUS, {
    error_code: TRANSPORT_CODE,
    message: reason instanceof Error ? reason.message : String(reason),
    details: {},
  });

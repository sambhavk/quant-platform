/**
 * The one place a request leaves the app (coding-frontend-react).
 *
 * Components never call `fetch`: they call a hook, which calls a service,
 * which calls this. That is what keeps the error shape, the JSON handling and
 * the base prefix in one place instead of at fifty call sites.
 */
import { API_PREFIX } from '@/constants/config';
import { ENDPOINTS } from '@/constants/endpoints';
import { ApiError, transportError } from './api-error';
import type { ApiErrorBody } from '@/types/domain';

const NO_CONTENT = 204;
const JSON_CONTENT_TYPE = 'application/json';

export type QueryValue =
  string | number | boolean | undefined | null | readonly (string | number)[];

/**
 * `/health` lives outside the API prefix, because a liveness probe that needed
 * the same router as the data would answer for the router rather than for the
 * process (S-9).
 */
const UNPREFIXED = new Set<string>([ENDPOINTS.health]);

const searchFrom = (query: Record<string, QueryValue> | undefined): string => {
  if (!query) return '';
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null) continue;
    if (Array.isArray(value)) {
      for (const one of value) params.append(key, String(one));
      continue;
    }
    params.append(key, String(value));
  }
  const search = params.toString();
  return search ? `?${search}` : '';
};

const prefixFor = (path: string): string => (UNPREFIXED.has(path) ? '' : API_PREFIX);

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  query?: Record<string, QueryValue>;
  body?: unknown;
  signal?: AbortSignal;
}

/**
 * Resolves to the parsed body, or throws `ApiError`. A 204 resolves to
 * undefined, because an endpoint that answers 204 has nothing to say.
 */
export const request = async <TResult>(
  path: string,
  options: RequestOptions = {},
): Promise<TResult> => {
  const { method = 'GET', query, body, signal } = options;
  let response: Response;
  try {
    const init: RequestInit = { method, signal: signal ?? null };
    if (body !== undefined) {
      init.headers = { 'Content-Type': JSON_CONTENT_TYPE };
      init.body = JSON.stringify(body);
    }
    response = await fetch(`${prefixFor(path)}${path}${searchFrom(query)}`, init);
  } catch (reason) {
    throw transportError(reason);
  }
  if (!response.ok) {
    throw new ApiError(response.status, (await response.json()) as ApiErrorBody);
  }
  if (response.status === NO_CONTENT) {
    return undefined as TResult;
  }
  return (await response.json()) as TResult;
};

/**
 * A request whose answer has no body: a 204, which is what every delete here
 * returns. It exists so a caller never has to write `request<void>`, which
 * would make the result type unusable in a promise chain.
 */
export const requestNoContent = async (
  path: string,
  options: RequestOptions = {},
): Promise<void> => {
  await request<unknown>(path, options);
};

/** The URL of a direct download, for an anchor the browser follows itself. */
export const downloadUrl = (path: string, query?: Record<string, QueryValue>): string =>
  `${API_PREFIX}${path}${searchFrom(query)}`;

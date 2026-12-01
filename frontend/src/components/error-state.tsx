/**
 * The error one of the four states (S-12, S-8.1).
 *
 * The `error_code` is shown beside the message because it is what the person
 * can search for and what the backend's own tests name; a transport failure
 * has no code of its own and says so.
 */
import { COPY } from '@/constants/copy';
import { ApiError } from '@/services/api-error';

interface ErrorStateProps {
  error: unknown;
  onRetry?: () => void;
}

const UNKNOWN_MESSAGE = 'Something went wrong.';

const describe = (error: unknown): { code: string | null; message: string } => {
  if (error instanceof ApiError) {
    return { code: error.code, message: error.message };
  }
  return { code: null, message: error instanceof Error ? error.message : UNKNOWN_MESSAGE };
};

export const ErrorState = ({ error, onRetry }: ErrorStateProps) => {
  const { code, message } = describe(error);
  return (
    <div className="panel error" role="alert">
      <h2>{COPY.states.errorTitle}</h2>
      <p>{message}</p>
      {code === null ? null : <p className="k">{code}</p>}
      {onRetry === undefined ? null : (
        <button type="button" className="btn" onClick={onRetry}>
          {COPY.states.retry}
        </button>
      )}
    </div>
  );
};

/**
 * One place that turns a query's state into one of the four renders (S-12).
 *
 * Without it every table would re-decide the order of the checks, and the one
 * that forgot `isPending` before `data` would flash an empty state while the
 * first read was still in flight.
 */
import type { ReactNode } from 'react';
import { EmptyState } from './empty-state';
import { ErrorState } from './error-state';
import { LoadingState } from './loading-state';

interface AsyncSectionProps<TData> {
  isPending: boolean;
  error: unknown;
  data: TData | undefined;
  isEmpty?: (data: TData) => boolean;
  emptyMessage: string;
  emptyAction?: ReactNode;
  onRetry?: () => void;
  skeletonRows?: number;
  children: (data: TData) => ReactNode;
}

export const AsyncSection = <TData,>({
  isPending,
  error,
  data,
  isEmpty,
  emptyMessage,
  emptyAction,
  onRetry,
  skeletonRows,
  children,
}: AsyncSectionProps<TData>) => {
  if (isPending) {
    return <LoadingState {...(skeletonRows === undefined ? {} : { rows: skeletonRows })} />;
  }
  if (error !== null && error !== undefined) {
    return <ErrorState error={error} {...(onRetry === undefined ? {} : { onRetry })} />;
  }
  if (data === undefined) {
    return (
      <ErrorState
        error={new Error(emptyMessage)}
        {...(onRetry === undefined ? {} : { onRetry })}
      />
    );
  }
  if (isEmpty?.(data) === true) {
    return (
      <EmptyState
        message={emptyMessage}
        {...(emptyAction === undefined ? {} : { action: emptyAction })}
      />
    );
  }
  return <>{children(data)}</>;
};

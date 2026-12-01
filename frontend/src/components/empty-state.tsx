/**
 * The empty one of the four states: a sentence and the action that fills it
 * (S-12). An empty screen is an invitation to act, never a blank.
 */
import type { ReactNode } from 'react';

interface EmptyStateProps {
  message: string;
  action?: ReactNode;
}

export const EmptyState = ({ message, action }: EmptyStateProps) => (
  <div className="panel empty">
    <p>{message}</p>
    {action}
  </div>
);

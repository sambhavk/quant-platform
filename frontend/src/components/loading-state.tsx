/** The loading one of the four states every data-driven view renders (S-12). */
import { COPY } from '@/constants/copy';

interface LoadingStateProps {
  rows?: number;
}

const DEFAULT_ROWS = 3;

export const LoadingState = ({ rows = DEFAULT_ROWS }: LoadingStateProps) => (
  <div className="panel" aria-busy="true" aria-label={COPY.states.loadingLabel}>
    <div className="skeleton">
      {Array.from({ length: rows }, (_unused, index) => (
        <span key={index} className="skeleton-row" />
      ))}
    </div>
  </div>
);

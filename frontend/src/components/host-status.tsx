/**
 * What the rail says about the process it is talking to (S-9, S-12).
 *
 * A dot plus words, never a dot alone: colour is never the only signal.
 */
import { COPY } from '@/constants/copy';
import { HEALTH_STATUS_OK } from '@/constants/config';
import { useHealth } from '@/hooks/use-health';

const HEALTHY_DOT = '\u25cf';

export const HostStatus = () => {
  const { data, isPending, isError } = useHealth();
  if (isPending) {
    return <p className="host">{COPY.shell.hostChecking}</p>;
  }
  if (isError) {
    return (
      <p className="host" role="alert">
        {COPY.shell.hostUnreachable}
      </p>
    );
  }
  return (
    <p className="host">
      {data.status === HEALTH_STATUS_OK ? <i aria-hidden="true">{HEALTHY_DOT}</i> : null}{' '}
      {COPY.shell.hostLine(data.status, data.database, data.alembic_head)}
    </p>
  );
};

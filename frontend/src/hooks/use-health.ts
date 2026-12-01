/** The rail's host line: is the API up, is Postgres reachable, which head. */
import { useQuery } from '@tanstack/react-query';
import { readHealth } from '@/services/health-service';

const HEALTH_POLL_INTERVAL_MS = 15_000;

export const useHealth = () =>
  useQuery({
    queryKey: ['health'],
    queryFn: () => readHealth(),
    refetchInterval: HEALTH_POLL_INTERVAL_MS,
  });

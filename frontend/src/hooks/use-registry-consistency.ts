/**
 * Whether every stored registry key still resolves (S-25.2 G-8).
 *
 * Read-only by design: an unresolvable key is reported for a person to decide
 * about, never raised and never repaired by a screen.
 */
import { useQuery } from '@tanstack/react-query';
import { readRegistryConsistency } from '@/services/system-service';

const REGISTRY_CONSISTENCY_KEY = 'registry-consistency';

export const useRegistryConsistency = () =>
  useQuery({
    queryKey: [REGISTRY_CONSISTENCY_KEY],
    queryFn: readRegistryConsistency,
  });

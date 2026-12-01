/** The indicator registry, which every plot and builder picks layers from. */
import { useQuery } from '@tanstack/react-query';
import { listIndicators } from '@/services/indicator-service';

export const INDICATORS_KEY = 'indicators';

export const useIndicators = () =>
  useQuery({ queryKey: [INDICATORS_KEY], queryFn: () => listIndicators() });

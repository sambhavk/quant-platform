/**
 * One registry, read by name (S-12.0, R-18).
 *
 * The registry path is the only argument, so registering a new implementation
 * on the backend makes it selectable with no change here (AC-ext-5).
 */
import { useQuery } from '@tanstack/react-query';
import { LIST_STALE_TIME_MS } from '@/constants/config';
import { listCatalog, type CatalogRegistry } from '@/services/catalog-service';

export const CATALOG_KEY = 'catalog';

export const useCatalog = (registry: CatalogRegistry) =>
  useQuery({
    queryKey: [CATALOG_KEY, registry],
    queryFn: () => listCatalog(registry),
    staleTime: LIST_STALE_TIME_MS,
  });

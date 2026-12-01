/**
 * The artifact store as the Storage tab reads it, re-walks it and prunes it
 * (S-25.2 G-8).
 *
 * The check writes its answer straight into the query cache rather than
 * invalidating it: the POST already returns the fresh report, so re-reading it
 * would walk nothing and cost one more round trip.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  checkArtifactStore,
  deleteArtifactOrphan,
  readArtifactStore,
} from '@/services/system-service';

const ARTIFACT_STORE_KEY = 'artifact-store';

export const useArtifactStore = () =>
  useQuery({ queryKey: [ARTIFACT_STORE_KEY], queryFn: readArtifactStore });

export const useArtifactStoreCheck = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: checkArtifactStore,
    onSuccess: (report) => {
      queryClient.setQueryData([ARTIFACT_STORE_KEY], report);
    },
  });
};

export const useDeleteArtifactOrphan = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (relativePath: string) => deleteArtifactOrphan(relativePath),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: [ARTIFACT_STORE_KEY] });
    },
  });
};

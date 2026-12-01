/**
 * What is on disk and whether the database agrees with it (S-25.2 G-8).
 *
 * The read and the walk are two calls on purpose: the GET answers from the
 * database, while the POST crawls the artifact directory and digests every
 * file, which is work the person asks for rather than work a screen does on
 * its own every time it opens.
 */
import { ENDPOINTS } from '@/constants/endpoints';
import { request } from './api-client';
import type { ArtifactStore, BarStorage, Page, RegistryConsistency } from '@/types/domain';

/** The states the check reports for an artifact, as the backend names them. */
export const ARTIFACT_STATE_MATCHES = 'matches';
export const ARTIFACT_STATE_SUPERSEDED = 'superseded';
export const ARTIFACT_STATE_FILE_MISSING = 'file_missing';
export const ARTIFACT_STATE_DIGEST_MISMATCH = 'digest_mismatch';
export const ARTIFACT_STATE_ORPHAN = 'orphan';

/** The states that are a finding rather than a healthy row. */
export const PROBLEM_ARTIFACT_STATES: readonly string[] = [
  ARTIFACT_STATE_FILE_MISSING,
  ARTIFACT_STATE_DIGEST_MISMATCH,
  ARTIFACT_STATE_ORPHAN,
];

export const readArtifactStore = (): Promise<ArtifactStore> =>
  request<ArtifactStore>(ENDPOINTS.systemArtifacts);

/** Re-walks the directory and re-digests every file, then reports. */
export const checkArtifactStore = (): Promise<ArtifactStore> =>
  request<ArtifactStore>(ENDPOINTS.systemArtifactsCheck, { method: 'POST' });

/**
 * Deletes one file no trained model claims. The backend refuses anything a
 * model still references and anything a fit may be about to record, so the
 * screen offers it only for an orphan and shows the refusal if it comes.
 */
export const deleteArtifactOrphan = async (relativePath: string): Promise<void> => {
  await request<unknown>(ENDPOINTS.systemArtifactOrphans, {
    method: 'DELETE',
    body: { relative_path: relativePath },
  });
};

export const readRegistryConsistency = (): Promise<RegistryConsistency> =>
  request<RegistryConsistency>(ENDPOINTS.systemRegistryConsistency);

export interface BarStoragePageQuery {
  limit: number;
  offset: number;
}

export const listBarStorage = (query: BarStoragePageQuery): Promise<Page<BarStorage>> =>
  request<Page<BarStorage>>(ENDPOINTS.systemBars, {
    query: { limit: query.limit, offset: query.offset },
  });

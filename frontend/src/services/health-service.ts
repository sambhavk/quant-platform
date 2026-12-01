/** The health endpoint, which is what the rail's host line reads (S-9). */
import { ENDPOINTS } from '@/constants/endpoints';
import { request } from './api-client';
import type { components } from '@/types/api';

export type Health = components['schemas']['HealthResponse'];

export const readHealth = (): Promise<Health> => request<Health>(ENDPOINTS.health);

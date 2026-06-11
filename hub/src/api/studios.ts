import { apiRequest } from './client';
import type { StudioInfo, StudioManifest } from '../types/nof';

export async function listStudios(): Promise<{ studios: StudioInfo[] }> {
  return apiRequest<{ studios: StudioInfo[] }>('/api/studios');
}

export async function getStudioManifest(studioId: string): Promise<StudioManifest> {
  return apiRequest<StudioManifest>(`/api/studios/${studioId}/manifest`);
}

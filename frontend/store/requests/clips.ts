// Clips & reels requests — backend app/modules/clips/router.py.

import { apiClient } from '@/lib/api-client';
import type {
  Clip, ClipCreatePayload, ClipUpdatePayload, ReelDetail, ReelSummary, ReelUpdatePayload,
} from '@/types/clips';

export const clipsRequests = {
  create(transcriptId: string, body: ClipCreatePayload) {
    return apiClient.post<Clip>(`/transcripts/${transcriptId}/clips`, body);
  },

  list(projectId: string, filters: { transcript_id?: string; tag?: string; speaker?: string } = {}) {
    return apiClient.get<Clip[]>(`/projects/${projectId}/clips`, { params: filters });
  },

  update(clipId: string, body: ClipUpdatePayload) {
    return apiClient.patch<Clip>(`/clips/${clipId}`, body);
  },

  remove(clipId: string) {
    return apiClient.delete<{ deleted: string }>(`/clips/${clipId}`);
  },

  /** Needs the bearer token, so it is fetched as a Blob and played from an object URL.
   *  The first request cuts the clip on the server (a few seconds), later ones are cached. */
  mediaBlob(clipId: string) {
    return apiClient.get<Blob>(`/clips/${clipId}/media`, { responseType: 'blob', timeout: 120000 });
  },

  // --- reels ---
  createReel(projectId: string, body: { title: string; clip_ids: string[] }) {
    return apiClient.post<ReelDetail>(`/projects/${projectId}/reels`, body);
  },

  listReels(projectId: string) {
    return apiClient.get<ReelSummary[]>(`/projects/${projectId}/reels`);
  },

  getReel(reelId: string) {
    return apiClient.get<ReelDetail>(`/reels/${reelId}`);
  },

  updateReel(reelId: string, body: ReelUpdatePayload) {
    return apiClient.patch<ReelDetail>(`/reels/${reelId}`, body);
  },

  removeReel(reelId: string) {
    return apiClient.delete<{ deleted: string }>(`/reels/${reelId}`);
  },

  render(reelId: string, maskPii = false) {
    return apiClient.post<ReelDetail>(`/reels/${reelId}/render`, { mask_pii: maskPii });
  },

  downloadBlob(reelId: string) {
    return apiClient.get<Blob>(`/reels/${reelId}/download`, { responseType: 'blob', timeout: 300000 });
  },
};

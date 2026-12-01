// Analysis requests — backend app/modules/analysis/router.py.

import { apiClient } from '@/lib/api-client';
import type { GridCreatePayload, GridDetail, GridSummary, Report } from '@/types/analysis';

export const analysisRequests = {
  list(projectId: string) {
    return apiClient.get<GridSummary[]>(`/projects/${projectId}/grids`);
  },

  create(projectId: string, body: GridCreatePayload) {
    return apiClient.post<GridSummary>(`/projects/${projectId}/grids`, body);
  },

  get(gridId: string) {
    return apiClient.get<GridDetail>(`/grids/${gridId}`);
  },

  update(gridId: string, body: { name?: string; questions?: string[] }) {
    return apiClient.patch<GridSummary>(`/grids/${gridId}`, body);
  },

  run(gridId: string) {
    return apiClient.post<GridSummary>(`/grids/${gridId}/run`);
  },

  remove(gridId: string) {
    return apiClient.delete<{ deleted: string }>(`/grids/${gridId}`);
  },

  report(gridId: string) {
    return apiClient.get<Report>(`/grids/${gridId}/report`);
  },

  /** .docx needs the bearer token, so it is fetched as a Blob and saved client-side. */
  reportDocx(gridId: string, maskPii = false) {
    return apiClient.get<Blob>(`/grids/${gridId}/report.docx`, { responseType: 'blob', params: maskPii ? { mask_pii: true } : undefined });
  },

  /** PowerPoint deck (grid + content analysis); fetched as a Blob like the .docx. */
  reportPptx(gridId: string, maskPii = false) {
    return apiClient.get<Blob>(`/grids/${gridId}/report.pptx`, { responseType: 'blob', params: maskPii ? { mask_pii: true } : undefined });
  },
};

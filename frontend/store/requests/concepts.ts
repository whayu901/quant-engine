// Concept testing requests — backend app/modules/concepts/router.py.

import { apiClient } from '@/lib/api-client';
import type {
  StudyCreatePayload, StudyDetail, StudyResults, StudySummary, StudyUpdatePayload,
} from '@/types/concepts';

export const conceptRequests = {
  list(projectId: string) {
    return apiClient.get<StudySummary[]>(`/projects/${projectId}/concept-tests`);
  },
  create(projectId: string, body: StudyCreatePayload) {
    return apiClient.post<StudySummary>(`/projects/${projectId}/concept-tests`, body);
  },
  get(id: string) {
    return apiClient.get<StudyDetail>(`/concept-tests/${id}`);
  },
  results(id: string) {
    return apiClient.get<StudyResults>(`/concept-tests/${id}/results`);
  },
  update(id: string, body: StudyUpdatePayload) {
    return apiClient.patch<StudyDetail>(`/concept-tests/${id}`, body);
  },
  run(id: string) {
    return apiClient.post<StudySummary>(`/concept-tests/${id}/run`);
  },
  remove(id: string) {
    return apiClient.delete<{ deleted: string }>(`/concept-tests/${id}`);
  },
};

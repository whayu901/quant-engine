// Integrations requests — backend app/modules/integrations/router.py.

import { apiClient } from '@/lib/api-client';
import type {
  ImportPayload, IntegrationProvider, IntegrationStatus, MeetingRecording,
} from '@/types/integrations';
import type { Transcript } from '@/types/transcripts';

export const integrationsRequests = {
  list() {
    return apiClient.get<IntegrationStatus[]>('/integrations');
  },

  /** URL to send the browser to (provider consent screen). */
  connect(provider: IntegrationProvider) {
    return apiClient.get<{ auth_url: string }>(`/integrations/${provider}/connect`);
  },

  disconnect(provider: IntegrationProvider) {
    return apiClient.delete<{ disconnected: string }>(`/integrations/${provider}`);
  },

  recordings(provider: IntegrationProvider, days = 30) {
    return apiClient.get<MeetingRecording[]>(`/integrations/${provider}/recordings`, { params: { days } });
  },

  importInterview(projectId: string, body: ImportPayload) {
    return apiClient.post<Transcript>(`/projects/${projectId}/imports`, body);
  },
};

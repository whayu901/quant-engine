// Server-state for the Integrations domain.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { integrationsRequests } from '@/store/requests/integrations';
import { transcriptKeys } from '@/store/queries/transcripts';
import type { ImportPayload, IntegrationProvider } from '@/types/integrations';

export const integrationKeys = {
  all: ['integrations'] as const,
  status: () => [...integrationKeys.all, 'status'] as const,
  recordings: (provider: IntegrationProvider) => [...integrationKeys.all, 'recordings', provider] as const,
};

export function useIntegrations() {
  return useQuery({ queryKey: integrationKeys.status(), queryFn: integrationsRequests.list });
}

/** Asks the backend for the consent URL and navigates the browser there. */
export function useConnectIntegration() {
  return useMutation({
    mutationFn: (provider: IntegrationProvider) => integrationsRequests.connect(provider),
    onSuccess: (res) => { window.location.href = res.auth_url; },
  });
}

export function useDisconnectIntegration() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (provider: IntegrationProvider) => integrationsRequests.disconnect(provider),
    onSuccess: () => qc.invalidateQueries({ queryKey: integrationKeys.status() }),
  });
}

export function useMeetingRecordings(provider: IntegrationProvider | null) {
  return useQuery({
    queryKey: integrationKeys.recordings(provider ?? 'google'),
    queryFn: () => integrationsRequests.recordings(provider as IntegrationProvider),
    enabled: !!provider,
    staleTime: 0,
    retry: false,
  });
}

export function useImportInterview(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ImportPayload) => integrationsRequests.importInterview(projectId, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: transcriptKeys.list(projectId) }),
  });
}

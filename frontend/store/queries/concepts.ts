// Server-state for qualitative concept tests.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { conceptRequests } from '@/store/requests/concepts';
import { isStudyBusy, type StudyCreatePayload, type StudyUpdatePayload } from '@/types/concepts';

const POLL_MS = 2500;

export const conceptKeys = {
  all: ['concepts'] as const,
  list: (projectId: string) => [...conceptKeys.all, 'list', projectId] as const,
  results: (id: string) => [...conceptKeys.all, 'results', id] as const,
};

/** Polls while any test in the project is still running. */
export function useConceptTests(projectId: string) {
  return useQuery({
    queryKey: conceptKeys.list(projectId),
    queryFn: () => conceptRequests.list(projectId),
    enabled: !!projectId,
    refetchInterval: (q) => (q.state.data?.some(isStudyBusy) ? POLL_MS : false),
  });
}

/** Setup + status + results in one payload (results are empty until the run finishes). */
export function useConceptResults(id: string) {
  return useQuery({
    queryKey: conceptKeys.results(id),
    queryFn: () => conceptRequests.results(id),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data && isStudyBusy(q.state.data) ? POLL_MS : false),
  });
}

export function useCreateConceptTest(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: StudyCreatePayload) => conceptRequests.create(projectId, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: conceptKeys.list(projectId) }),
  });
}

export function useConceptActions(id: string, projectId: string) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: conceptKeys.all });
  return {
    run: useMutation({ mutationFn: () => conceptRequests.run(id), onSuccess: refresh }),
    update: useMutation({ mutationFn: (body: StudyUpdatePayload) => conceptRequests.update(id, body), onSuccess: refresh }),
    remove: useMutation({
      mutationFn: () => conceptRequests.remove(id),
      onSuccess: () => qc.invalidateQueries({ queryKey: conceptKeys.list(projectId) }),
    }),
  };
}

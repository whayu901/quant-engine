// Server-state for analysis grids + content analysis reports.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { analysisRequests } from '@/store/requests/analysis';
import { isGridBusy, type GridCreatePayload } from '@/types/analysis';

const POLL_MS = 2500;

export const analysisKeys = {
  all: ['analysis'] as const,
  list: (projectId: string) => [...analysisKeys.all, 'list', projectId] as const,
  grid: (id: string) => [...analysisKeys.all, 'grid', id] as const,
  report: (id: string) => [...analysisKeys.all, 'report', id] as const,
};

/** Polls while any grid in the project is still running. */
export function useGrids(projectId: string) {
  return useQuery({
    queryKey: analysisKeys.list(projectId),
    queryFn: () => analysisRequests.list(projectId),
    enabled: !!projectId,
    refetchInterval: (q) => (q.state.data?.some(isGridBusy) ? POLL_MS : false),
  });
}

export function useGrid(gridId: string) {
  return useQuery({
    queryKey: analysisKeys.grid(gridId),
    queryFn: () => analysisRequests.get(gridId),
    enabled: !!gridId,
    refetchInterval: (q) => (q.state.data && isGridBusy(q.state.data) ? POLL_MS : false),
  });
}

export function useReport(gridId: string, enabled: boolean) {
  return useQuery({
    queryKey: analysisKeys.report(gridId),
    queryFn: () => analysisRequests.report(gridId),
    enabled: !!gridId && enabled,
  });
}

export function useCreateGrid(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: GridCreatePayload) => analysisRequests.create(projectId, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: analysisKeys.list(projectId) }),
  });
}

export function useGridActions(gridId: string, projectId: string) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: analysisKeys.all });
  return {
    run: useMutation({ mutationFn: () => analysisRequests.run(gridId), onSuccess: refresh }),
    update: useMutation({
      mutationFn: (body: { name?: string; questions?: string[] }) => analysisRequests.update(gridId, body),
      onSuccess: refresh,
    }),
    remove: useMutation({
      mutationFn: () => analysisRequests.remove(gridId),
      onSuccess: () => qc.invalidateQueries({ queryKey: analysisKeys.list(projectId) }),
    }),
  };
}

// Server-state for the Projects domain.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { projectsRequests } from '@/store/requests/projects';

export const projectKeys = {
  all: ['projects'] as const,
  list: () => [...projectKeys.all, 'list'] as const,
  options: () => [...projectKeys.all, 'options'] as const,
  detail: (id: string) => [...projectKeys.all, 'detail', id] as const,
};

export function useProjects() {
  return useQuery({ queryKey: projectKeys.list(), queryFn: projectsRequests.list });
}

export function useProjectOptions() {
  return useQuery({
    queryKey: projectKeys.options(),
    queryFn: projectsRequests.listOptions,
    retry: false,
  });
}

export function useProject(projectId: string) {
  return useQuery({
    queryKey: projectKeys.detail(projectId),
    queryFn: () => projectsRequests.get(projectId),
    enabled: !!projectId,
  });
}

export function useCreateProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: projectsRequests.create,
    onSuccess: () => qc.invalidateQueries({ queryKey: projectKeys.all }),
  });
}

export function useDeleteProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: projectsRequests.remove,
    onSuccess: () => qc.invalidateQueries({ queryKey: projectKeys.all }),
  });
}

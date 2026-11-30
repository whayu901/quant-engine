// Server-state for the Projects domain.

import { useQuery } from '@tanstack/react-query';
import { projectsRequests } from '@/store/requests/projects';

export const projectKeys = {
  all: ['projects'] as const,
  options: () => [...projectKeys.all, 'options'] as const,
};

export function useProjectOptions() {
  return useQuery({
    queryKey: projectKeys.options(),
    queryFn: projectsRequests.listOptions,
    retry: false,
  });
}

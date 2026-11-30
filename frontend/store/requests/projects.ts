// Projects requests — plain HTTP calls (backend router prefix /projects).

import { apiClient } from '@/lib/api-client';

export interface ProjectOption {
  id: string;
  name: string;
}

interface Page<T> { items: T[] }

export const projectsRequests = {
  /** Backend returns PaginatedResponse<Project> ({ items, total, ... }). */
  async listOptions(): Promise<ProjectOption[]> {
    const res = await apiClient.get<Page<ProjectOption> | ProjectOption[]>('/projects');
    return Array.isArray(res) ? res : res.items ?? [];
  },
};

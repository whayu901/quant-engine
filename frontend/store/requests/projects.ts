// Projects requests — plain HTTP calls (backend router prefix /projects).

import { apiClient } from '@/lib/api-client';

export interface Project {
  id: string;
  name: string;
  description?: string | null;
  created_at: string;
}

/** Minimal shape used by pickers (e.g. the Fieldwork QC "New batch" dialog). */
export type ProjectOption = Pick<Project, 'id' | 'name'>;

interface Page<T> {
  items: T[];
  total: number;
  skip: number;
  limit: number;
  has_more: boolean;
}

export const projectsRequests = {
  /** Backend returns PaginatedResponse<Project>; the max page size is 100. */
  async list(): Promise<Project[]> {
    const res = await apiClient.get<Page<Project>>('/projects', { params: { limit: 100 } });
    return res.items ?? [];
  },

  async listOptions(): Promise<ProjectOption[]> {
    return (await projectsRequests.list()).map(({ id, name }) => ({ id, name }));
  },

  get(projectId: string) {
    return apiClient.get<Project>(`/projects/${projectId}`);
  },

  create(body: { name: string; description?: string }) {
    return apiClient.post<Project>('/projects', body);
  },

  remove(projectId: string) {
    return apiClient.delete<{ deleted: string }>(`/projects/${projectId}`);
  },
};

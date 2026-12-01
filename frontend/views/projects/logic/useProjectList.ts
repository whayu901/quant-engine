'use client';

import { useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useCreateProject, useDeleteProject, useProjects } from '@/store/queries/projects';
import type { Project } from '@/store/requests/projects';

/** All state + handlers for the project list. */
export function useProjectList() {
  const router = useRouter();
  const projectsQuery = useProjects();
  const createProject = useCreateProject();
  const deleteProject = useDeleteProject();

  const [search, setSearch] = useState('');
  const [dialogOpen, setDialogOpen] = useState(false);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [toDelete, setToDelete] = useState<Project | null>(null);

  const projects = useMemo(() => {
    const q = search.trim().toLowerCase();
    const all = projectsQuery.data ?? [];
    return q ? all.filter((p) => `${p.name} ${p.description ?? ''}`.toLowerCase().includes(q)) : all;
  }, [projectsQuery.data, search]);

  const create = () => {
    if (!name.trim()) return;
    createProject.mutate(
      { name: name.trim(), description: description.trim() },
      {
        onSuccess: (p) => {
          setDialogOpen(false); setName(''); setDescription('');
          router.push(`/projects/${p.id}`);
        },
      },
    );
  };

  const confirmDelete = () => {
    if (!toDelete) return;
    deleteProject.mutate(toDelete.id, { onSuccess: () => setToDelete(null) });
  };

  return {
    projects,
    total: projectsQuery.data?.length ?? 0,
    isLoading: projectsQuery.isLoading,
    error: projectsQuery.error as Error | null,
    search, setSearch,
    openProject: (id: string) => router.push(`/projects/${id}`),
    dialog: {
      open: dialogOpen, name, description, setName, setDescription,
      busy: createProject.isPending,
      error: (createProject.error as Error | null)?.message ?? null,
      openDialog: () => setDialogOpen(true),
      closeDialog: () => setDialogOpen(false),
      create,
    },
    deletion: {
      target: toDelete,
      ask: setToDelete,
      cancel: () => setToDelete(null),
      confirm: confirmDelete,
      busy: deleteProject.isPending,
      error: (deleteProject.error as Error | null)?.message ?? null,
    },
  };
}

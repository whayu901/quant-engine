'use client';

import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useBatches, useCreateBatch, useImportBatch, useRunBatch } from '@/store/queries/fieldwork';
import { useProjectOptions } from '@/store/queries/projects';
import { useImportWizard } from './useImportWizard';

/** All state + handlers for the QC batch list (BatchListView is presentational). */
export function useBatchList() {
  const router = useRouter();
  const batchesQuery = useBatches();
  const projectsQuery = useProjectOptions();
  const createBatch = useCreateBatch();
  const importBatch = useImportBatch();
  const runBatch = useRunBatch();
  const importWizard = useImportWizard();

  const [dialogOpen, setDialogOpen] = useState(false);
  const [name, setName] = useState('');
  const [projectId, setProjectId] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);
  const importTarget = useRef<string | null>(null);

  const projects = projectsQuery.data ?? [];

  // Pre-select the only project so creating a batch is just "name -> Create".
  useEffect(() => {
    if (!projectId && projects.length === 1) setProjectId(projects[0].id);
  }, [projects, projectId]);

  const openDialog = () => setDialogOpen(true);
  const closeDialog = () => setDialogOpen(false);

  const create = () => {
    if (!name || !projectId) return;
    createBatch.mutate(
      { project_id: projectId, name },
      { onSuccess: () => { setDialogOpen(false); setName(''); setProjectId(''); } },
    );
  };

  /** Opens the hidden file picker for a given batch. */
  const pickFileFor = (batchId: string) => {
    importTarget.current = batchId;
    fileInputRef.current?.click();
  };

  /** Import the chosen CSV/XLSX, then run the detectors on success. */
  const onFileChosen = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    const batchId = importTarget.current;
    e.target.value = '';
    if (!file || !batchId) return;
    importBatch.mutate({ batchId, file }, { onSuccess: () => runBatch.mutate(batchId) });
  };

  return {
    batches: batchesQuery.data?.items ?? [],
    isLoading: batchesQuery.isLoading,
    error: batchesQuery.error,
    projects,
    dialog: {
      open: dialogOpen, name, projectId,
      canCreate: !!name && !!projectId && !createBatch.isPending,
      createFailed: createBatch.isError,
      setName, setProjectId, openDialog, closeDialog, create,
    },
    fileInputRef,
    onFileChosen,
    pickFileFor,
    importWizard,
    /** Opens the CAPI import wizard for a batch (replaces the bare file picker). */
    openImportWizard: (batchId: string) => importWizard.start(batchId),
    rerun: (batchId: string) => runBatch.mutate(batchId),
    openBatch: (batchId: string) => router.push(`/fieldwork-qc/${batchId}`),
  };
}

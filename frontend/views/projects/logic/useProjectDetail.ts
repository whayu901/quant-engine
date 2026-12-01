'use client';

import { useState } from 'react';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { useProject } from '@/store/queries/projects';
import {
  useAddInterview, useDeleteTranscript, useRetryTranscription, useTranscripts,
} from '@/store/queries/transcripts';
import { useCreateGrid, useGrids } from '@/store/queries/analysis';
import { useConceptTests, useCreateConceptTest } from '@/store/queries/concepts';
import type { AddInterviewInput } from '@/components/moleculs/transcripts/AddInterviewDialog';
import type { GridFormValues } from '@/components/moleculs/analysis/GridFormDialog';
import type { ConceptFormValues } from '@/components/moleculs/concepts/ConceptFormDialog';
import { isTranscribing, type Transcript } from '@/types/transcripts';

export type ProjectTab = 'interviews' | 'analysis' | 'concepts' | 'clips';

/** All state + handlers for one project: interviews (add/list) and analysis grids. */
export function useProjectDetail() {
  const router = useRouter();
  const projectId = String(useParams().projectId);
  const searchParams = useSearchParams();
  const tabParam = searchParams.get('tab');
  const tab: ProjectTab = tabParam === 'analysis' || tabParam === 'concepts' || tabParam === 'clips' ? tabParam : 'interviews';

  const project = useProject(projectId);
  const transcripts = useTranscripts(projectId);
  const grids = useGrids(projectId);
  const createGrid = useCreateGrid(projectId);
  const [gridDialogOpen, setGridDialogOpen] = useState(false);
  const conceptTests = useConceptTests(projectId);
  const createConcept = useCreateConceptTest(projectId);
  const [conceptDialogOpen, setConceptDialogOpen] = useState(false);
  const add = useAddInterview(projectId);
  const retry = useRetryTranscription(projectId);
  const remove = useDeleteTranscript(projectId);

  const [addOpen, setAddOpen] = useState(false);
  const [toDelete, setToDelete] = useState<Transcript | null>(null);

  const adding = add.uploadRecording.isPending || add.uploadText.isPending || add.paste.isPending;
  const addError = (add.uploadRecording.error || add.uploadText.error || add.paste.error) as Error | null;

  const closeAdd = () => {
    setAddOpen(false);
    add.uploadRecording.reset(); add.uploadText.reset(); add.paste.reset();
  };

  const submitAdd = (input: AddInterviewInput) => {
    const onSuccess = () => closeAdd();
    if (input.kind === 'recording') add.uploadRecording.mutate(input, { onSuccess });
    else if (input.kind === 'text') add.uploadText.mutate(input, { onSuccess });
    else add.paste.mutate(input, { onSuccess });
  };

  const items = transcripts.data ?? [];
  const readyInterviews = items.filter((t) => ['done', 'ready', 'completed'].includes(t.transcription_status));

  const submitGrid = (v: GridFormValues) =>
    createGrid.mutate(
      { name: v.name, questions: v.questions, transcript_ids: v.transcriptIds },
      { onSuccess: (g) => { setGridDialogOpen(false); router.push(`/projects/${projectId}/grids/${g.id}`); } },
    );

  const submitConcept = (v: ConceptFormValues) =>
    createConcept.mutate(
      { name: v.name, concepts: v.concepts, dimensions: v.dimensions, transcript_ids: v.transcriptIds },
      { onSuccess: (t) => { setConceptDialogOpen(false); router.push(`/projects/${projectId}/concepts/${t.id}`); } },
    );

  return {
    projectId,
    project: project.data,
    isLoading: project.isLoading || transcripts.isLoading,
    error: (project.error || transcripts.error) as Error | null,
    tab,
    setTab: (t: ProjectTab | 'chat') => (t === 'chat'
      ? router.push(`/projects/${projectId}/chat`)
      : router.replace(`/projects/${projectId}${t === 'interviews' ? '' : `?tab=${t}`}`)),
    grids: grids.data ?? [],
    gridsLoading: grids.isLoading,
    readyInterviews,
    openGrid: (gridId: string) => router.push(`/projects/${projectId}/grids/${gridId}`),
    gridDialog: {
      open: gridDialogOpen,
      openDialog: () => { createGrid.reset(); setGridDialogOpen(true); },
      close: () => setGridDialogOpen(false),
      submit: submitGrid,
      busy: createGrid.isPending,
      error: (createGrid.error as Error | null)?.message ?? null,
    },
    conceptTests: conceptTests.data ?? [],
    conceptsLoading: conceptTests.isLoading,
    openConcept: (id: string) => router.push(`/projects/${projectId}/concepts/${id}`),
    conceptDialog: {
      open: conceptDialogOpen,
      openDialog: () => { createConcept.reset(); setConceptDialogOpen(true); },
      close: () => setConceptDialogOpen(false),
      submit: submitConcept,
      busy: createConcept.isPending,
      error: (createConcept.error as Error | null)?.message ?? null,
    },
    transcripts: items,
    transcribingCount: items.filter(isTranscribing).length,
    goToProjects: () => router.push('/projects'),
    openTranscript: (t: Transcript) => router.push(`/projects/${projectId}/transcripts/${t.id}`),
    retry: (t: Transcript) => retry.mutate(t.id),
    retrying: retry.isPending,
    addDialog: { open: addOpen, openDialog: () => setAddOpen(true), close: closeAdd,
                 submit: submitAdd, busy: adding, error: addError?.message ?? null },
    deletion: {
      target: toDelete,
      ask: setToDelete,
      cancel: () => { setToDelete(null); remove.reset(); },
      confirm: () => toDelete && remove.mutate(toDelete.id, { onSuccess: () => setToDelete(null) }),
      busy: remove.isPending,
      error: (remove.error as Error | null)?.message ?? null,
    },
  };
}

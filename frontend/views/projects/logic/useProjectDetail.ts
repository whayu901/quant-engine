'use client';

import { useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useProject } from '@/store/queries/projects';
import {
  useAddInterview, useDeleteTranscript, useRetryTranscription, useTranscripts,
} from '@/store/queries/transcripts';
import type { AddInterviewInput } from '@/components/moleculs/transcripts/AddInterviewDialog';
import { isTranscribing, type Transcript } from '@/types/transcripts';

/** All state + handlers for one project: its interviews and adding new ones. */
export function useProjectDetail() {
  const router = useRouter();
  const projectId = String(useParams().projectId);

  const project = useProject(projectId);
  const transcripts = useTranscripts(projectId);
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

  return {
    projectId,
    project: project.data,
    isLoading: project.isLoading || transcripts.isLoading,
    error: (project.error || transcripts.error) as Error | null,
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

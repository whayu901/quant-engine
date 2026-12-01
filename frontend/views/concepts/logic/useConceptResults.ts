'use client';

import { useMemo, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useProject } from '@/store/queries/projects';
import { useTranscripts } from '@/store/queries/transcripts';
import { useConceptActions, useConceptResults } from '@/store/queries/concepts';
import type { Evidence } from '@/components/moleculs/analysis/EvidenceDrawer';
import type { ConceptFormValues } from '@/components/moleculs/concepts/ConceptFormDialog';
import type { Participant } from '@/types/analysis';
import {
  isStudyBusy, type Claim, type ConceptCell, type ConceptDef, type Preference, type Scorecard, type Theme,
} from '@/types/concepts';

/** All state + handlers for one concept test: results, evidence, edit/run/delete. */
export function useConceptResultsView() {
  const router = useRouter();
  const params = useParams();
  const projectId = String(params.projectId);
  const studyId = String(params.studyId);

  const project = useProject(projectId);
  const transcripts = useTranscripts(projectId);
  const results = useConceptResults(studyId);
  const s = results.data;
  const busy = !!s && isStudyBusy(s);
  const actions = useConceptActions(studyId, projectId);

  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const cellIndex = useMemo(
    () => new Map((s?.cells ?? []).map((c) => [`${c.participant_id}|${c.concept_id}`, c])), [s?.cells]);
  const cellFor = (p: Participant, conceptId: string): ConceptCell | undefined => cellIndex.get(`${p.id}|${conceptId}`);

  const showCell = (p: Participant, c: ConceptDef, cell: ConceptCell) => setEvidence({
    eyebrow: c.label, title: `${p.label} · ${p.transcript_title}`, summary: cell.summary, citations: cell.citations,
  });
  const showTheme = (card: Scorecard, kind: 'like' | 'dislike', t: Theme) => setEvidence({
    eyebrow: `${card.label} · ${kind === 'like' ? 'Like' : 'Dislike'} (${t.count} participant${t.count === 1 ? '' : 's'})`,
    title: t.text, citations: t.citations,
  });
  const showClaim = (eyebrow: string, c: Claim) => setEvidence({ eyebrow, title: c.text, citations: c.citations });
  const showPreference = (p: Preference, who: string) => setEvidence({
    eyebrow: `Prefers ${p.concept_label}`, title: who, summary: p.reason, citations: p.citations,
  });

  const save = (v: ConceptFormValues) => actions.update.mutate(
    { name: v.name, concepts: v.concepts, dimensions: v.dimensions, transcript_ids: v.transcriptIds },
    { onSuccess: (d) => { setEditOpen(false); if (d.status === 'pending') actions.run.mutate(); } },
  );

  const readyInterviews = (transcripts.data ?? []).filter((t) => ['done', 'ready', 'completed'].includes(t.transcription_status));

  return {
    projectId,
    projectName: project.data?.name ?? 'Project',
    study: s,
    isLoading: results.isLoading,
    error: results.error as Error | null,
    busy,
    cellFor, showCell, showTheme, showClaim, showPreference,
    evidence, closeEvidence: () => setEvidence(null),
    rerun: () => actions.run.mutate(),
    rerunning: actions.run.isPending,
    actionError: ((actions.run.error || actions.remove.error) as Error | null)?.message ?? null,
    edit: {
      open: editOpen, openDialog: () => { actions.update.reset(); setEditOpen(true); }, close: () => setEditOpen(false),
      submit: save, busy: actions.update.isPending, error: (actions.update.error as Error | null)?.message ?? null,
      interviews: readyInterviews,
      initial: s ? {
        name: s.name, dimensions: s.dimensions.map((d) => d.label), transcriptIds: s.transcript_ids,
        concepts: s.concepts.map((c) => ({ label: c.label, description: c.description, aliases: c.aliases })),
      } : undefined,
    },
    deletion: {
      open: confirmDelete, ask: () => setConfirmDelete(true), cancel: () => setConfirmDelete(false),
      confirm: () => actions.remove.mutate(undefined, { onSuccess: () => router.replace(`/projects/${projectId}?tab=concepts`) }),
      busy: actions.remove.isPending,
    },
    goToProjects: () => router.push('/projects'),
    goToProject: () => router.push(`/projects/${projectId}?tab=concepts`),
  };
}

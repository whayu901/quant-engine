'use client';

import { useMemo, useState } from 'react';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { useProject } from '@/store/queries/projects';
import { useGrid, useGridActions, useReport } from '@/store/queries/analysis';
import { analysisRequests } from '@/store/requests/analysis';
import type { Evidence } from '@/components/moleculs/analysis/EvidenceDrawer';
import type { GridFormValues } from '@/components/moleculs/analysis/GridFormDialog';
import { isGridBusy, type Cell, type KeyPoint, type Participant, type QuestionReport } from '@/types/analysis';

/** Blob responses carry the JSON error body as a Blob; pull the readable message out of it. */
async function readableError(e: unknown): Promise<string> {
  const data = (e as { response?: { data?: unknown } })?.response?.data;
  if (data instanceof Blob) {
    try {
      const j = JSON.parse(await data.text());
      const d = j?.detail;
      return typeof d === 'string' ? d : d?.message ?? 'Export failed.';
    } catch { /* fall through */ }
  }
  return (e as Error)?.message || 'Export failed.';
}

export type GridTab = 'grid' | 'report';

/** All state + handlers for one analysis grid: the grid, the report, evidence, edit/run/export. */
export function useGridView() {
  const router = useRouter();
  const params = useParams();
  const projectId = String(params.projectId);
  const gridId = String(params.gridId);
  const tab: GridTab = useSearchParams().get('tab') === 'report' ? 'report' : 'grid';

  const project = useProject(projectId);
  const grid = useGrid(gridId);
  const g = grid.data;
  const busy = !!g && isGridBusy(g);
  const report = useReport(gridId, tab === 'report' && g?.status === 'done');
  const actions = useGridActions(gridId, projectId);

  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const cellIndex = useMemo(
    () => new Map((g?.cells ?? []).map((c) => [`${c.participant_id}|${c.question_id}`, c])), [g?.cells]);
  const cellFor = (p: Participant, questionId: string): Cell | undefined => cellIndex.get(`${p.id}|${questionId}`);
  const questionText = (id: string) => g?.questions.find((q) => q.id === id)?.text ?? '';

  const showCell = (p: Participant, c: Cell) => setEvidence({
    eyebrow: questionText(c.question_id), title: `${p.label} · ${p.transcript_title}`,
    summary: c.summary, citations: c.citations,
  });
  const showPoint = (q: QuestionReport, point: KeyPoint) =>
    setEvidence({ eyebrow: q.text, title: point.text, citations: point.citations });

  const saveEdit = (v: GridFormValues) => actions.update.mutate(
    { name: v.name, questions: v.questions },
    { onSuccess: () => { setEditOpen(false); actions.run.mutate(); } },
  );

  const [exportAnchor, setExportAnchor] = useState<HTMLElement | null>(null);

  /** `maskPii` = the client copy: names, phones, IDs replaced by the transcript Masked-view placeholders (UU PDP). */
  const exportAs = async (format: 'docx' | 'pptx', maskPii = false) => {
    setExportAnchor(null);
    setExporting(true); setExportError(null);
    try {
      const blob = format === 'pptx' ? await analysisRequests.reportPptx(gridId, maskPii) : await analysisRequests.reportDocx(gridId, maskPii);
      const url = URL.createObjectURL(blob);
      const a = Object.assign(document.createElement('a'), {
        href: url, download: `content-analysis-${(g?.name ?? 'analysis').replace(/[^\w.-]+/g, '_')}${maskPii ? '-masked' : ''}.${format}`,
      });
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setExportError(await readableError(e));
    } finally {
      setExporting(false);
    }
  };

  return {
    projectId,
    projectName: project.data?.name ?? 'Project',
    grid: g,
    isLoading: grid.isLoading,
    error: grid.error as Error | null,
    busy,
    tab,
    setTab: (t: GridTab) => router.replace(`/projects/${projectId}/grids/${gridId}${t === 'report' ? '?tab=report' : ''}`),
    // grid
    cellFor,
    showCell,
    // report
    report: report.data,
    reportLoading: report.isLoading,
    showPoint,
    exportAs, exporting, exportError, dismissExportError: () => setExportError(null),
    exportMenu: { anchor: exportAnchor, open: (el: HTMLElement) => setExportAnchor(el), close: () => setExportAnchor(null) },
    // evidence drawer
    evidence, closeEvidence: () => setEvidence(null),
    // actions
    rerun: () => actions.run.mutate(),
    rerunning: actions.run.isPending,
    actionError: ((actions.run.error || actions.update.error || actions.remove.error) as Error | null)?.message ?? null,
    edit: { open: editOpen, openDialog: () => setEditOpen(true), close: () => setEditOpen(false),
            submit: saveEdit, busy: actions.update.isPending },
    deletion: {
      open: confirmDelete, ask: () => setConfirmDelete(true), cancel: () => setConfirmDelete(false),
      confirm: () => actions.remove.mutate(undefined, {
        onSuccess: () => router.replace(`/projects/${projectId}?tab=analysis`) }),
      busy: actions.remove.isPending,
    },
    // nav
    goToProjects: () => router.push('/projects'),
    goToProject: () => router.push(`/projects/${projectId}?tab=analysis`),
  };
}

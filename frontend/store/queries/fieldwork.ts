// Server-state for the Fieldwork QC domain (React Query plays the role of the
// Redux slices in web-ecommerce). Views never call these directly — their
// logic hook (views/fieldwork-qc/logic/use*.ts) does.

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fieldworkService } from '@/store/requests/fieldwork';
import type { FieldworkBatch, FlagResolvePayload, ImportMapping, QcRules, QcStatus } from '@/types/fieldwork';

const POLL_MS = 2000;   // while an import or QC run is in progress
const isBusy = (b?: FieldworkBatch) => b?.status === 'running' || b?.status === 'importing';

export const fieldworkKeys = {
  all: ['fieldwork'] as const,
  setup: (id: string) => [...fieldworkKeys.all, 'setup', id] as const,
  batches: () => [...fieldworkKeys.all, 'batches'] as const,
  batch: (id: string) => [...fieldworkKeys.all, 'batch', id] as const,
  report: (id: string) => [...fieldworkKeys.all, 'report', id] as const,
  interviewers: (id: string) => [...fieldworkKeys.all, 'interviewers', id] as const,
  interviews: (id: string, status?: QcStatus) =>
    [...fieldworkKeys.all, 'interviews', id, status ?? 'all'] as const,
  importProfiles: () => [...fieldworkKeys.all, 'import-profiles'] as const,
  interview: (id: string) => [...fieldworkKeys.all, 'interview', id] as const,
  audit: (id: string) => [...fieldworkKeys.all, 'audit', id] as const,
  auditEvents: (id: string) => [...fieldworkKeys.all, 'audit-events', id] as const,
};

export function useBatches() {
  return useQuery({
    queryKey: fieldworkKeys.batches(),
    queryFn: () => fieldworkService.listBatches({ limit: 100 }),
    refetchInterval: (q) => (q.state.data?.items.some(isBusy) ? POLL_MS : false),
  });
}

export function useBatch(batchId: string) {
  return useQuery({
    queryKey: fieldworkKeys.batch(batchId),
    queryFn: () => fieldworkService.getBatch(batchId),
    enabled: !!batchId,
    refetchInterval: (q) => (isBusy(q.state.data) ? POLL_MS : false),
  });
}

/** The batch's questionnaire, the rules in effect, and which checks can run. */
export function useBatchSetup(batchId: string) {
  return useQuery({
    queryKey: fieldworkKeys.setup(batchId),
    queryFn: () => fieldworkService.getSetup(batchId),
    enabled: !!batchId,
  });
}

/** Save the rules, then run QC with them: saved rules never sit next to old flags. */
export function useSaveRulesAndRun(batchId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: { rules: QcRules; reason?: string }) => {
      await fieldworkService.updateRules(batchId, body);
      return fieldworkService.runBatch(batchId);
    },
    onSettled: () => qc.invalidateQueries({ queryKey: fieldworkKeys.all }),
  });
}

export function useReport(batchId: string) {
  return useQuery({
    queryKey: fieldworkKeys.report(batchId),
    queryFn: () => fieldworkService.getReport(batchId),
    enabled: !!batchId,
  });
}

export function useInterviewers(batchId: string) {
  return useQuery({
    queryKey: fieldworkKeys.interviewers(batchId),
    queryFn: () => fieldworkService.listInterviewers(batchId),
    enabled: !!batchId,
  });
}

export function useInterviews(batchId: string, status?: QcStatus) {
  return useQuery({
    queryKey: fieldworkKeys.interviews(batchId, status),
    queryFn: () => fieldworkService.listInterviews(batchId, { status, limit: 100 }),
    enabled: !!batchId,
  });
}

export function useInterview(interviewId: string) {
  return useQuery({
    queryKey: fieldworkKeys.interview(interviewId),
    queryFn: () => fieldworkService.getInterview(interviewId),
    enabled: !!interviewId,
  });
}

export function useCreateBatch() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { project_id: string; name: string; source?: string }) =>
      fieldworkService.createBatch(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: fieldworkKeys.batches() }),
  });
}

export function useImportBatch() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ batchId, file }: { batchId: string; file: File }) =>
      fieldworkService.importBatch(batchId, file),
    onSuccess: (_data, { batchId }) => {
      qc.invalidateQueries({ queryKey: fieldworkKeys.batch(batchId) });
      qc.invalidateQueries({ queryKey: fieldworkKeys.batches() });
    },
  });
}

export function useRunBatch() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (batchId: string) => fieldworkService.runBatch(batchId),
    onSuccess: () => {
      // A run recomputes flags, statuses, report and interviewer scores.
      qc.invalidateQueries({ queryKey: fieldworkKeys.all });
    },
  });
}

export function useResolveFlag(interviewId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ flagId, body }: { flagId: string; body: FlagResolvePayload }) =>
      fieldworkService.resolveFlag(flagId, body),
    onSuccess: () => {
      // Re-fetch the interview so its recomputed qc_status is reflected.
      qc.invalidateQueries({ queryKey: fieldworkKeys.interview(interviewId) });
      // The audit report, event list and dashboard report depend on review state.
      qc.invalidateQueries({ queryKey: [...fieldworkKeys.all, 'audit'] });
      qc.invalidateQueries({ queryKey: [...fieldworkKeys.all, 'audit-events'] });
      qc.invalidateQueries({ queryKey: [...fieldworkKeys.all, 'report'] });
    },
  });
}

// --- CAPI import wizard ---------------------------------------------------------

export function useImportProfiles(enabled = true) {
  return useQuery({
    queryKey: fieldworkKeys.importProfiles(),
    queryFn: () => fieldworkService.listImportProfiles(),
    enabled,
  });
}

export function usePreviewImport() {
  return useMutation({
    mutationFn: ({ file, profile, mapping }: { file: File; profile?: string; mapping?: ImportMapping }) =>
      fieldworkService.previewImport(file, { profile, mapping }),
  });
}

export function useImportWithMapping() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { batchId: string; file: File; profile?: string; mapping?: ImportMapping; saveAs?: string }) =>
      fieldworkService.importWithMapping(v.batchId, v.file,
        { profile: v.profile, mapping: v.mapping, saveAs: v.saveAs }),
    onSuccess: (_d, { batchId }) => {
      qc.invalidateQueries({ queryKey: fieldworkKeys.batch(batchId) });
      qc.invalidateQueries({ queryKey: fieldworkKeys.batches() });
      qc.invalidateQueries({ queryKey: fieldworkKeys.importProfiles() });
    },
  });
}

export function useDeleteImportProfile() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => fieldworkService.deleteImportProfile(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: fieldworkKeys.importProfiles() }),
  });
}

// --- audit trail + audit report ---------------------------------------------------

export function useAuditReport(batchId: string) {
  return useQuery({
    queryKey: fieldworkKeys.audit(batchId),
    queryFn: () => fieldworkService.getAuditReport(batchId),
    enabled: !!batchId,
  });
}

export function useAuditEvents(batchId: string, limit = 8) {
  return useQuery({
    queryKey: [...fieldworkKeys.auditEvents(batchId), limit],
    queryFn: () => fieldworkService.listAuditEvents(batchId, { limit }),
    enabled: !!batchId,
  });
}

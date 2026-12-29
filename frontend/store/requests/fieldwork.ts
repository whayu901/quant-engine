// Fieldwork QC requests — one file per domain (web-ecommerce `store/requests`).
// Plain HTTP calls only; caching lives in store/queries/fieldwork.ts.
// All paths are under the backend router prefix /api/v1/fieldwork-qc.

import { apiClient } from '@/lib/api-client';
import type {
  BatchSetup,
  QcRules,
  FieldworkBatch,
  FieldworkPage,
  Interview,
  InterviewDetail,
  InterviewerScore,
  FieldworkReport,
  QCFlag,
  FlagResolvePayload,
  QcStatus,
  QCReviewEvent,
  AuditReport,
  ImportMapping,
  ImportPreview,
  ImportProfile,
  ImportResult,
} from '@/types/fieldwork';

const BASE = '/api/v1/fieldwork-qc';

class FieldworkService {
  listBatches(params: { project_id?: string; skip?: number; limit?: number } = {}) {
    return apiClient.get<FieldworkPage<FieldworkBatch>>(`${BASE}/batches`, { params });
  }

  getBatch(batchId: string) {
    return apiClient.get<FieldworkBatch>(`${BASE}/batches/${batchId}`);
  }

  createBatch(body: { project_id: string; name: string; source?: string }) {
    return apiClient.post<FieldworkBatch>(`${BASE}/batches`, body);
  }

  importBatch(batchId: string, file: File) {
    const form = new FormData();
    form.append('file', file);
    return apiClient.post<{ import_job_id: string; batch_id: string; status: string;
      result_summary?: Record<string, unknown>; error?: string }>(
      `${BASE}/batches/${batchId}/import`, form,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    );
  }

  // --- CAPI import wizard -------------------------------------------------------
  private importForm(file: File, opts: { profile?: string; mapping?: ImportMapping; saveAs?: string }) {
    const form = new FormData();
    form.append('file', file);
    if (opts.profile) form.append('profile', opts.profile);
    if (opts.mapping) form.append('mapping', JSON.stringify(opts.mapping));
    if (opts.saveAs) form.append('save_as', opts.saveAs);
    return form;
  }

  previewImport(file: File, opts: { profile?: string; mapping?: ImportMapping } = {}) {
    return apiClient.post<ImportPreview>(`${BASE}/imports/preview`, this.importForm(file, opts),
      { headers: { 'Content-Type': 'multipart/form-data' } });
  }

  importWithMapping(batchId: string, file: File,
                    opts: { profile?: string; mapping?: ImportMapping; saveAs?: string }) {
    return apiClient.post<ImportResult>(`${BASE}/batches/${batchId}/import-with-mapping`,
      this.importForm(file, opts), { headers: { 'Content-Type': 'multipart/form-data' } });
  }

  listImportProfiles() {
    return apiClient.get<ImportProfile[]>(`${BASE}/import-profiles`);
  }

  deleteImportProfile(id: string) {
    return apiClient.delete(`${BASE}/import-profiles/${id}`);
  }

  runBatch(batchId: string) {
    return apiClient.post<FieldworkBatch>(`${BASE}/batches/${batchId}/run`);
  }

  getSetup(batchId: string) {
    return apiClient.get<BatchSetup>(`${BASE}/batches/${batchId}/setup`);
  }

  updateRules(batchId: string, body: { rules: QcRules; reason?: string }) {
    return apiClient.put<FieldworkBatch>(`${BASE}/batches/${batchId}/rules`, body);
  }

  listInterviews(batchId: string, params: { status?: QcStatus; skip?: number; limit?: number } = {}) {
    return apiClient.get<FieldworkPage<Interview>>(`${BASE}/batches/${batchId}/interviews`, { params });
  }

  getInterview(interviewId: string) {
    return apiClient.get<InterviewDetail>(`${BASE}/interviews/${interviewId}`);
  }

  listInterviewers(batchId: string) {
    return apiClient.get<InterviewerScore[]>(`${BASE}/batches/${batchId}/interviewers`);
  }

  getReport(batchId: string) {
    return apiClient.get<FieldworkReport>(`${BASE}/batches/${batchId}/report`);
  }

  resolveFlag(flagId: string, body: FlagResolvePayload) {
    return apiClient.post<QCFlag>(`${BASE}/flags/${flagId}/resolve`, body);
  }

  // --- audit trail + ISO 20252 audit report --------------------------------------
  getAuditReport(batchId: string) {
    return apiClient.get<AuditReport>(`${BASE}/batches/${batchId}/audit-report`);
  }

  listAuditEvents(batchId: string, params: { skip?: number; limit?: number; action?: string;
    interviewer_id?: string; check?: string; actor_id?: string } = {}) {
    return apiClient.get<FieldworkPage<QCReviewEvent>>(`${BASE}/batches/${batchId}/audit-events`, { params });
  }

  downloadAuditReport(batchId: string, format: 'docx' | 'xlsx') {
    return apiClient.get<Blob>(`${BASE}/batches/${batchId}/audit-report.${format}`,
      { responseType: 'blob', timeout: 120000 });
  }
}

export const fieldworkService = new FieldworkService();

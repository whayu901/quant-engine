'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useQueryClient } from '@tanstack/react-query';
import {
  fieldworkKeys, useAuditEvents, useAuditReport, useBatch, useBatchSetup, useInterviewers, useInterviews, useReport,
} from '@/store/queries/fieldwork';
import { fieldworkService } from '@/store/requests/fieldwork';
import { saveBlob } from '@/helpers/clips/format';
import { checkLabel } from '@/helpers/fieldwork/flagText';
import { STATUS_HEX } from '@/helpers/fieldwork/qcStatus';
import type { QcStatus } from '@/types/fieldwork';
import type { MapPoint } from '@/components/moleculs/fieldwork/InterviewMap';
import { useQcSetup } from './useQcSetup';

export type StatusFilter = QcStatus | 'all';

/** All state + derived data for one batch's QC dashboard. */
export function useBatchDashboard() {
  const router = useRouter();
  const batchId = String(useParams().batchId);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [downloading, setDownloading] = useState<'docx' | 'xlsx' | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const queryClient = useQueryClient();
  const batch = useBatch(batchId);
  const setup = useBatchSetup(batchId);
  const qcSetup = useQcSetup(batchId);
  const report = useReport(batchId);
  const interviewers = useInterviewers(batchId);
  const audit = useAuditReport(batchId);
  const auditEvents = useAuditEvents(batchId, 6);
  const interviews = useInterviews(batchId, statusFilter === 'all' ? undefined : statusFilter);

  const isRunning = batch.data?.status === 'running';
  const wasRunning = useRef(false);
  // The numbers on screen belong to the previous run until this one ends.
  useEffect(() => {
    if (wasRunning.current && !isRunning) queryClient.invalidateQueries({ queryKey: fieldworkKeys.all });
    wasRunning.current = isRunning;
  }, [isRunning, queryClient]);

  const checksNotRun = useMemo(() => (setup.data?.checks ?? [])
    .filter((c) => !c.ran && c.total > 0)   // an empty batch has nothing to check yet
    .map((c) => ({ label: checkLabel(c.check), reason: c.reason ?? '', needsSetup: c.needs_setup })), [setup.data]);

  const mapPoints: MapPoint[] = useMemo(() => (interviews.data?.items ?? [])
    .filter((iv) => iv.gps_lat != null && iv.gps_lng != null)
    .map((iv) => ({
      lat: iv.gps_lat as number,
      lng: iv.gps_lng as number,
      color: STATUS_HEX[iv.qc_status] ?? STATUS_HEX.pending,
      label: `${iv.external_id ?? iv.id} · ${iv.interviewer_id ?? ''}`,
    })), [interviews.data]);

  const byCheck = useMemo(() => Object.entries(report.data?.by_check ?? {})
    .map(([check, count]) => ({ check: checkLabel(check), count }))
    .sort((a, b) => b.count - a.count), [report.data]);

  const ranked = useMemo(() => [...(interviewers.data ?? [])]
    .sort((a, b) => (b.anomaly_score ?? 0) - (a.anomaly_score ?? 0)), [interviewers.data]);

  return {
    batchId,
    batchName: batch.data?.name ?? batchId,
    isLoading: batch.isLoading || report.isLoading || setup.isLoading,   // the map frames the area on first draw
    failed: !!batch.error || !!report.error || (!report.isLoading && !report.data),
    report: report.data,
    byCheck,
    ranked,
    bbox: setup.data?.rules.gps_bbox ?? null,
    isRunning,
    runError: batch.data?.status === 'failed' ? (batch.data.result_summary?.error ?? 'The last QC run failed.') : null,
    checksNotRun,
    qcSetup,
    mapPoints,
    interviews: interviews.data?.items ?? [],
    interviewsLoading: interviews.isLoading,
    statusFilter,
    setStatusFilter,
    audit: audit.data,
    auditEvents: auditEvents.data?.items ?? [],
    downloading,
    downloadError,
    downloadAudit: async (format: 'docx' | 'xlsx') => {
      setDownloading(format); setDownloadError(null);
      try {
        const blob = await fieldworkService.downloadAuditReport(batchId, format);
        const stem = (batch.data?.name ?? 'batch').replace(/[^\w\- ]+/g, '').trim().replace(/\s+/g, '_') || 'batch';
        saveBlob(blob, `fieldwork-validation-audit_${stem}.${format}`);
      } catch (e) {
        setDownloadError((e as Error).message || 'Could not generate the audit report.');
      } finally {
        setDownloading(null);
      }
    },
    goToBatches: () => router.push('/fieldwork-qc'),
    openInterview: (interviewId: string) =>
      router.push(`/fieldwork-qc/${batchId}/interviews/${interviewId}`),
  };
}

'use client';

import { useMemo, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useAuditEvents, useAuditReport, useBatch, useInterviewers, useInterviews, useReport } from '@/store/queries/fieldwork';
import { fieldworkService } from '@/store/requests/fieldwork';
import { saveBlob } from '@/helpers/clips/format';
import { checkLabel } from '@/helpers/fieldwork/flagText';
import { STATUS_HEX } from '@/helpers/fieldwork/qcStatus';
import { DEFAULT_GPS_BBOX, type GpsBbox, type QcStatus } from '@/types/fieldwork';
import type { MapPoint } from '@/components/moleculs/fieldwork/InterviewMap';

export type StatusFilter = QcStatus | 'all';

/** All state + derived data for one batch's QC dashboard. */
export function useBatchDashboard() {
  const router = useRouter();
  const batchId = String(useParams().batchId);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [downloading, setDownloading] = useState<'docx' | 'xlsx' | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const batch = useBatch(batchId);
  const report = useReport(batchId);
  const interviewers = useInterviewers(batchId);
  const audit = useAuditReport(batchId);
  const auditEvents = useAuditEvents(batchId, 6);
  const interviews = useInterviews(batchId, statusFilter === 'all' ? undefined : statusFilter);

  const bbox: GpsBbox = (batch.data?.rules?.['gps_bbox'] as GpsBbox) ?? DEFAULT_GPS_BBOX;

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
    isLoading: batch.isLoading || report.isLoading,
    failed: !!batch.error || !!report.error || (!report.isLoading && !report.data),
    report: report.data,
    byCheck,
    ranked,
    bbox,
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

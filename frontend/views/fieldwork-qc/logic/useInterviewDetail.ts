'use client';

import { useMemo, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useBatch, useInterview, useResolveFlag } from '@/store/queries/fieldwork';
import { naturalCompare } from '@/helpers/fieldwork/flagText';
import { DEFAULT_GPS_BBOX, type GpsBbox, type QCFlag } from '@/types/fieldwork';
import type { MapPoint } from '@/components/moleculs/fieldwork/InterviewMap';

function pinColorFor(flags: QCFlag[]): string {
  const checks = new Set(flags.filter((f) => f.status !== 'dismissed').map((f) => f.check));
  if (checks.has('gps_out_of_area')) return '#EF4444'; // red
  if (checks.has('gps_identical')) return '#F59E0B';   // amber
  return '#0066FF';
}

/** Backend errors arrive as {detail: string | {message}}. */
function errorText(err: unknown): string {
  const d = (err as { response?: { data?: { detail?: unknown } } }).response?.data?.detail;
  if (typeof d === 'string') return d;
  if (d && typeof d === 'object' && 'message' in d) return String((d as { message: unknown }).message);
  return (err as Error).message || 'Something went wrong.';
}

/** All state + handlers for one interview's QC detail and reviewer actions. */
export function useInterviewDetail() {
  const router = useRouter();
  const params = useParams();
  const batchId = String(params.batchId);
  const interviewId = String(params.interviewId);

  const batch = useBatch(batchId);
  const { data: iv, isLoading, error } = useInterview(interviewId);
  const resolveFlag = useResolveFlag(interviewId);
  // Dismissing a critical flag needs a written reason -> small dialog.
  const [pendingDismiss, setPendingDismiss] = useState<QCFlag | null>(null);

  const hasGps = iv?.gps_lat != null && iv?.gps_lng != null;

  const answers = useMemo(() => {
    const a = (iv?.answers ?? {}) as Record<string, unknown>;
    return Object.keys(a).sort(naturalCompare).map((key) => ({ key, value: String(a[key]) }));
  }, [iv]);

  // Critical flags first — the reviewer should see the strongest evidence on top.
  const flags = useMemo(() => [...(iv?.flags ?? [])].sort(
    (x, y) => Number(y.severity === 'critical') - Number(x.severity === 'critical')), [iv]);

  const mapPoints: MapPoint[] = iv && hasGps ? [{
    lat: iv.gps_lat as number, lng: iv.gps_lng as number,
    color: pinColorFor(iv.flags), label: `${iv.external_id ?? iv.id} · ${iv.interviewer_id ?? ''}`,
  }] : [];

  return {
    iv,
    isLoading,
    error,
    batchName: batch.data?.name ?? batchId,
    bbox: (batch.data?.rules?.['gps_bbox'] as GpsBbox) ?? DEFAULT_GPS_BBOX,
    hasGps,
    answers,
    flags,
    mapPoints,
    resolving: resolveFlag.isPending,
    confirmFlag: (flagId: string) => resolveFlag.mutate({ flagId, body: { status: 'confirmed' } }),
    dismissFlag: (flag: QCFlag) => {
      if (flag.severity === 'critical') { resolveFlag.reset(); setPendingDismiss(flag); return; }
      resolveFlag.mutate({ flagId: flag.id, body: { status: 'dismissed' } });
    },
    pendingDismiss,
    cancelDismiss: () => setPendingDismiss(null),
    submitDismiss: (reason: string) => {
      if (!pendingDismiss) return;
      resolveFlag.mutate({ flagId: pendingDismiss.id, body: { status: 'dismissed', note: reason } },
                         { onSuccess: () => setPendingDismiss(null) });
    },
    resolveError: resolveFlag.error ? errorText(resolveFlag.error) : null,
    history: [...(iv?.history ?? [])].reverse(),
    goToBatches: () => router.push('/fieldwork-qc'),
    goToBatch: () => router.push(`/fieldwork-qc/${batchId}`),
  };
}

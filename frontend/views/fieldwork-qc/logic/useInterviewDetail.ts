'use client';

import { useMemo } from 'react';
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

/** All state + handlers for one interview's QC detail and reviewer actions. */
export function useInterviewDetail() {
  const router = useRouter();
  const params = useParams();
  const batchId = String(params.batchId);
  const interviewId = String(params.interviewId);

  const batch = useBatch(batchId);
  const { data: iv, isLoading, error } = useInterview(interviewId);
  const resolveFlag = useResolveFlag(interviewId);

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
    dismissFlag: (flagId: string) => resolveFlag.mutate({ flagId, body: { status: 'dismissed' } }),
    goToBatches: () => router.push('/fieldwork-qc'),
    goToBatch: () => router.push(`/fieldwork-qc/${batchId}`),
  };
}

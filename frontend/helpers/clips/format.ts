// Pure display helpers for clips & reels.

import type { Clip, ReelStatus } from '@/types/clips';

export const clipSpeakers = (c: Clip) => (c.speaker_labels.length ? c.speaker_labels : c.speakers).join(', ');

/** 5.2 -> "0:05" ; quote clips (no recording) -> "text" */
export function clipLength(c: Clip): string {
  if (!c.has_media) return 'text';
  const s = Math.round(c.duration_sec);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

export const REEL_STATUS_LABEL: Record<ReelStatus, string> = {
  draft: 'Not rendered',
  processing: 'Rendering…',
  ready: 'Ready',
  failed: 'Failed',
};

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

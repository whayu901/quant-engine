// Pure display helpers for transcripts.

import type { MuiColor } from '@/helpers/fieldwork/qcStatus';
import type { SpeakerRole, TranscriptionStatus } from '@/types/transcripts';

/** 75.4 -> "1:15", 3725 -> "1:02:05" */
export function formatTime(sec?: number | null): string {
  if (sec == null || Number.isNaN(sec)) return '';
  const s = Math.max(0, Math.floor(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = String(s % 60).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${r}` : `${m}:${r}`;
}

export const STATUS_LABEL: Record<TranscriptionStatus, string> = {
  ready: 'Ready',
  done: 'Ready',
  pending: 'Queued',
  running: 'Transcribing',
  error: 'Failed',
};

export function statusColor(status: TranscriptionStatus): MuiColor {
  if (status === 'error') return 'error';
  if (status === 'pending' || status === 'running') return 'warning';
  return 'success';
}

export const ROLE_LABEL: Record<SpeakerRole, string> = {
  researcher: 'Researcher',
  participant: 'Participant',
};

// Researchers share one neutral colour; participants get distinct colours so a
// reader can follow who said what in an FGD.
const PARTICIPANT_COLORS = ['#0066FF', '#8B5CF6', '#10B981', '#F59E0B', '#EC4899', '#14B8A6', '#EF4444'];
const RESEARCHER_COLOR = '#64748B';

export function speakerColor(role: SpeakerRole, participantIndex: number): string {
  return role === 'researcher'
    ? RESEARCHER_COLOR
    : PARTICIPANT_COLORS[participantIndex % PARTICIPANT_COLORS.length];
}

export const LANGUAGE_OPTIONS = [
  { value: 'id', label: 'Bahasa Indonesia' },
  { value: 'en', label: 'English' },
  { value: '', label: 'Auto-detect' },
];

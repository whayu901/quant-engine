// Mirrors backend/app/modules/transcripts/schemas.py and app/schemas.py (TranscriptOut, SegmentOut).

export type TranscriptionStatus = 'ready' | 'pending' | 'running' | 'done' | 'error';
export type SpeakerRole = 'researcher' | 'participant';
export type InterviewMethod = 'FGD' | 'IDI' | 'other';

export interface Transcript {
  id: string;
  title: string;
  method: string;
  project_id: string;
  language?: string | null;
  transcription_status: TranscriptionStatus;
  transcription_error?: string | null;
  created_at: string;
}

export interface Segment {
  idx: number;
  speaker?: string | null;
  start_sec?: number | null;
  end_sec?: number | null;
  text?: string | null;
}

export interface Speaker {
  speaker: string;
  role: SpeakerRole;
  role_source: 'set' | 'guessed';
  label?: string | null;
  turns: number;
  talk_time_sec: number;
}

export interface MediaInfo {
  kind?: 'audio' | 'video' | null;
  filename?: string | null;
  content_type?: string | null;
  duration_sec?: number | null;
}

export interface TranscriptDetail extends Transcript {
  content: string;
  source_filename?: string | null;
  segments: Segment[];
  speakers: Speaker[];
  media?: MediaInfo | null;
}

export interface SpeakerRolesPayload {
  roles: Record<string, { role: SpeakerRole; label?: string | null }>;
}

/** A transcript that is still being produced — the list polls while any exist. */
export const isTranscribing = (t: Pick<Transcript, 'transcription_status'>) =>
  t.transcription_status === 'pending' || t.transcription_status === 'running';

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

// --- PII masking + translation (backend app/modules/transcripts: pii.py, translation.py) ---

export type TranscriptLanguage = 'en' | 'id';
/** What the viewer shows: the stored text, the PII-masked text, or a translation. */
export type TranscriptVariant = 'original' | 'masked' | 'translation';

export interface PiiSummary {
  total: number;
  by_type: Record<string, number>;   // NAMA, TELEPON, EMAIL, NIK, NPWP, REKENING, KARTU, ALAMAT, PLAT, TGL_LAHIR, ISTILAH
}

export interface MaskedSegment {
  idx: number;
  speaker?: string | null;           // "Moderator" / "Participant 1"
  start_sec?: number | null;
  end_sec?: number | null;
  text?: string | null;
}

export interface MaskedTranscript {
  transcript_id: string;
  segments: MaskedSegment[];
  speaker_labels: Record<string, string>;   // raw speaker -> masked label
  content?: string | null;
  summary: PiiSummary;
}

export type TranslationStatus = 'pending' | 'running' | 'done' | 'error';

export interface Translation {
  transcript_id: string;
  language: TranscriptLanguage;
  status: TranslationStatus;
  masked: boolean;                   // PII was masked before translating
  mode?: 'gemini' | 'claude' | null;
  model?: string | null;
  error?: string | null;
  progress_done: number;
  progress_total: number;
  updated_at?: string | null;
}

export interface TranslationDetail extends Translation {
  segments: { idx: number; text: string }[];
}

export const isTranslating = (t?: Pick<Translation, 'status'> | null) =>
  t?.status === 'pending' || t?.status === 'running';

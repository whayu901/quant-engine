// Mirrors backend/app/modules/integrations/schemas.py.

export type IntegrationProvider = 'google' | 'zoom';
export type ImportSource = 'recording' | 'transcript';

export interface IntegrationStatus {
  provider: IntegrationProvider;
  label: string;
  configured: boolean;
  connected: boolean;
  account?: string | null;
  connected_at?: string | null;
}

export interface MeetingRecording {
  id: string;
  title: string;
  start_time?: string | null;
  duration_sec?: number | null;
  has_recording: boolean;
  has_transcript: boolean;
  processing: boolean;
  size_bytes?: number | null;
}

export interface ImportPayload {
  provider: IntegrationProvider;
  recording_id: string;
  source: ImportSource;
  title?: string;
  language?: string;
  method?: string;
}

export const PROVIDER_LABEL: Record<IntegrationProvider, string> = {
  google: 'Google Meet',
  zoom: 'Zoom',
};

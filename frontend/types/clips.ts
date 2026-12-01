// Mirrors backend/app/modules/clips/schemas.py.

export interface Clip {
  id: string;
  project_id: string;
  transcript_id: string;
  transcript_title: string;
  title: string;
  note?: string | null;
  tags: string[];
  quote_text: string;
  speakers: string[];
  speaker_labels: string[];
  start_idx?: number | null;
  end_idx?: number | null;
  start_sec: number;
  end_sec: number;
  duration_sec: number;
  /** false = text-only quote clip (no recording): shown as a text card in reels. */
  has_media: boolean;
  media_kind?: 'audio' | 'video' | null;
  created_at: string;
}

/** Select by turn range (inclusive) or by seconds. */
export interface ClipCreatePayload {
  start_idx?: number;
  end_idx?: number;
  start_sec?: number;
  end_sec?: number;
  title?: string;
  note?: string;
  tags?: string[];
}

export interface ClipUpdatePayload { title?: string; note?: string; tags?: string[] }

export type ReelStatus = 'draft' | 'processing' | 'ready' | 'failed';

export interface ReelSummary {
  id: string;
  project_id: string;
  title: string;
  status: ReelStatus;
  error?: string | null;
  clip_count: number;
  duration_sec: number;
  download_ready: boolean;
  mask_pii?: boolean;
  created_at: string;
  updated_at?: string | null;
}

export interface ReelDetail extends ReelSummary {
  items: { position: number; clip: Clip }[];
}

export interface ReelUpdatePayload { title?: string; clip_ids?: string[] }

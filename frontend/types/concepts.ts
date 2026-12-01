// Mirrors backend/app/modules/concepts/schemas.py.

import type { AnalysisMode } from '@/types/analysis';
import type { Citation, Participant } from '@/types/analysis';

export type StudyStatus = 'pending' | 'running' | 'done' | 'error';
export type Sentiment = 'positive' | 'mixed' | 'negative' | 'neutral';

export const SENTIMENTS: Sentiment[] = ['positive', 'mixed', 'negative', 'neutral'];

export interface ConceptDef { id: string; label: string; description: string; aliases: string[] }
export interface Dimension { id: string; label: string }

export interface StudySummary {
  id: string;
  project_id: string;
  name: string;
  status: StudyStatus;
  error?: string | null;
  mode?: AnalysisMode | null;
  model?: string | null;
  progress: { done: number; total: number };
  concept_count: number;
  interview_count: number;
  created_at: string;
  run_at?: string | null;
}

export interface StudyDetail extends StudySummary {
  concepts: ConceptDef[];
  dimensions: Dimension[];
  interviews: { id: string; title: string }[];
  transcript_ids: string[];
}

export interface Claim { text: string; citations: Citation[] }
export interface Theme extends Claim { count: number }

export interface ConceptCell {
  participant_id: string;
  concept_id: string;
  discussed: boolean;
  summary: string;
  sentiment?: Sentiment | null;
  ratings: Record<string, number>;
  likes: Claim[];
  dislikes: Claim[];
  citations: Citation[];
}

export interface Rating { dimension_id: string; label: string; avg?: number | null; n: number }

export interface Scorecard {
  concept_id: string;
  label: string;
  summary: string;
  discussed: number;
  total: number;
  sentiment_counts: Record<Sentiment, number>;
  sentiment_n: number;
  sentiment_pct: Record<Sentiment, number | null>;
  ratings: Rating[];
  top_likes: Theme[];
  top_dislikes: Theme[];
}

export interface Preference {
  participant_id: string;
  concept_id: string;
  concept_label: string;
  reason: string;
  citations: Citation[];
}

export interface Overall {
  preferred_concept_id?: string | null;
  preferred_label?: string | null;
  summary: string;
  reasons: Claim[];
  preferences: Preference[];
}

export interface StudyResults extends StudyDetail {
  participants: Participant[];
  scorecards: Scorecard[];
  overall: Overall;
  cells: ConceptCell[];
}

export interface ConceptInput { label: string; description: string; aliases: string[] }

export interface StudyCreatePayload {
  name: string;
  concepts: ConceptInput[];
  dimensions?: string[];
  transcript_ids?: string[];
}

export type StudyUpdatePayload = Partial<StudyCreatePayload>;

export const isStudyBusy = (s: Pick<StudySummary, 'status'>) => s.status === 'pending' || s.status === 'running';

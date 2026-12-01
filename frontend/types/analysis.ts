// Mirrors backend/app/modules/analysis/schemas.py.

export type GridStatus = 'pending' | 'running' | 'done' | 'error';
export type CellStatus = 'answered' | 'not_discussed';
export type AnalysisMode = 'claude' | 'gemini' | 'extractive';

export interface GridSummary {
  id: string;
  project_id: string;
  name: string;
  status: GridStatus;
  error?: string | null;
  mode?: AnalysisMode | null;
  model?: string | null;
  progress: { done: number; total: number };
  question_count: number;
  interview_count: number;
  created_at: string;
  run_at?: string | null;
}

export interface Question { id: string; text: string }

export interface Citation {
  transcript_id: string;
  transcript_title: string;
  segment_idx: number;
  speaker: string;
  speaker_label: string;
  text: string;
  start_sec?: number | null;
}

export interface Participant {
  id: string;
  transcript_id: string;
  transcript_title: string;
  speaker: string;
  label: string;
}

export interface Cell {
  participant_id: string;
  question_id: string;
  status: CellStatus;
  summary: string;
  citations: Citation[];
}

export interface GridDetail extends GridSummary {
  questions: Question[];
  participants: Participant[];
  cells: Cell[];
}

export interface KeyPoint { text: string; citations: Citation[] }

export interface QuestionReport {
  id: string;
  text: string;
  summary: string;
  coverage: { discussed: number; total: number };
  points: KeyPoint[];
}

export interface Report {
  grid_id: string;
  grid_name: string;
  status: GridStatus;
  mode?: AnalysisMode | null;
  model?: string | null;
  generated_at?: string | null;
  interviews: number;
  participants: number;
  questions: QuestionReport[];
}

export interface GridCreatePayload {
  name: string;
  questions: string[];
  transcript_ids?: string[];
}

export const isGridBusy = (g: Pick<GridSummary, 'status'>) =>
  g.status === 'pending' || g.status === 'running';

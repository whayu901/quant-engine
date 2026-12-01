// Mirrors backend/app/modules/chat/schemas.py.

import type { Citation } from '@/types/analysis';

export interface ChatSession {
  id: string;
  project_id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at?: string | null;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;        // contains [n] markers
  citations: Citation[];  // marker [n] = citations[n - 1]
  created_at: string;
}

export interface ChatDetail extends ChatSession {
  mode: 'claude' | 'gemini' | 'extractive';
  interviews: number;
  messages: ChatMessage[];
}

'use client';

import { Chip } from '@mui/material';
import type { Sentiment } from '@/types/concepts';

export const SENTIMENT_COLOR: Record<Sentiment, 'success' | 'warning' | 'error' | 'default'> = {
  positive: 'success', mixed: 'warning', negative: 'error', neutral: 'default',
};
export const SENTIMENT_HEX: Record<Sentiment, string> = {
  positive: '#2e7d32', mixed: '#ed6c02', negative: '#d32f2f', neutral: '#9e9e9e',
};

const LABEL: Record<Sentiment, string> = { positive: 'Positive', mixed: 'Mixed', negative: 'Negative', neutral: 'Neutral' };

/** Sentiment of one participant's reaction. Renders nothing in extractive mode (no sentiment). */
export function SentimentChip({ sentiment }: { sentiment?: Sentiment | null }) {
  if (!sentiment) return null;
  return <Chip size="small" color={SENTIMENT_COLOR[sentiment]} variant={sentiment === 'neutral' ? 'outlined' : 'filled'}
               label={LABEL[sentiment]} />;
}

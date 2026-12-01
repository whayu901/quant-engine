'use client';

import { Chip, CircularProgress, Stack } from '@mui/material';
import { AiModeChip } from '@/components/moleculs/ai/AiModeChip';
import type { StudySummary } from '@/types/concepts';

const LABEL = { pending: 'Queued', running: 'Analysing', done: 'Ready', error: 'Failed' } as const;
const COLOR = { pending: 'warning', running: 'warning', done: 'success', error: 'error' } as const;

/** Run status, plus which engine produced the results (Claude, Gemini or extractive). */
export function ConceptStatusChip({ study }: { study: StudySummary }) {
  const busy = study.status === 'pending' || study.status === 'running';
  const progress = busy && study.progress.total ? ` ${study.progress.done}/${study.progress.total}` : '';
  return (
    <Stack direction="row" spacing={1}>
      <Chip size="small" color={COLOR[study.status]} label={`${LABEL[study.status]}${progress}`}
            icon={busy ? <CircularProgress size={12} color="inherit" /> : undefined} />
      {study.status === 'done' && <AiModeChip mode={study.mode} model={study.model} />}
    </Stack>
  );
}

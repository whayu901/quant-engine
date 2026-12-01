'use client';

import { Chip, CircularProgress, Stack } from '@mui/material';
import { AiModeChip } from '@/components/moleculs/ai/AiModeChip';
import type { GridSummary } from '@/types/analysis';

const LABEL = { pending: 'Queued', running: 'Analysing', done: 'Ready', error: 'Failed' } as const;
const COLOR = { pending: 'warning', running: 'warning', done: 'success', error: 'error' } as const;

/** Run status, plus which engine produced the results (Claude, Gemini or extractive). */
export function GridStatusChip({ grid }: { grid: GridSummary }) {
  const busy = grid.status === 'pending' || grid.status === 'running';
  const progress = busy && grid.progress.total ? ` ${grid.progress.done}/${grid.progress.total}` : '';
  return (
    <Stack direction="row" spacing={1}>
      <Chip size="small" color={COLOR[grid.status]} label={`${LABEL[grid.status]}${progress}`}
            icon={busy ? <CircularProgress size={12} color="inherit" /> : undefined} />
      {grid.status === 'done' && <AiModeChip mode={grid.mode} model={grid.model} />}
    </Stack>
  );
}

'use client';

import { Chip, CircularProgress, Stack, Tooltip } from '@mui/material';
import { AutoAwesome, TextSnippet } from '@mui/icons-material';
import type { GridSummary } from '@/types/analysis';

const LABEL = { pending: 'Queued', running: 'Analysing', done: 'Ready', error: 'Failed' } as const;
const COLOR = { pending: 'warning', running: 'warning', done: 'success', error: 'error' } as const;

/** Run status, plus whether the results came from Claude or the offline extractive mode. */
export function GridStatusChip({ grid }: { grid: GridSummary }) {
  const busy = grid.status === 'pending' || grid.status === 'running';
  const progress = busy && grid.progress.total ? ` ${grid.progress.done}/${grid.progress.total}` : '';
  return (
    <Stack direction="row" spacing={1}>
      <Chip size="small" color={COLOR[grid.status]} label={`${LABEL[grid.status]}${progress}`}
            icon={busy ? <CircularProgress size={12} color="inherit" /> : undefined} />
      {grid.status === 'done' && grid.mode === 'claude' && (
        <Tooltip title={grid.model ? `Analysed by ${grid.model}` : 'Analysed by Claude'}>
          <Chip size="small" variant="outlined" icon={<AutoAwesome />} label="AI" />
        </Tooltip>
      )}
      {grid.status === 'done' && grid.mode === 'extractive' && (
        <Tooltip title="No Anthropic API key: cells show the participants' most relevant turns, not an AI summary">
          <Chip size="small" variant="outlined" icon={<TextSnippet />} label="Extractive" />
        </Tooltip>
      )}
    </Stack>
  );
}

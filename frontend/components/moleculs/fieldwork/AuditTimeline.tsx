'use client';

import { Box, Chip, Stack, Typography } from '@mui/material';
import { describeEvent, formatWhen, statusShift } from '@/helpers/fieldwork/auditText';
import type { QCReviewEvent } from '@/types/fieldwork';

const ACTION_COLOR: Record<string, 'success' | 'warning' | 'default' | 'info' | 'error'> = {
  confirmed: 'success', dismissed: 'warning', reopened: 'info', interview_excluded: 'error',
};

/** Newest-first list of audit events: who, what, when, why. */
export function AuditTimeline({ events, showInterview = false, emptyText = 'No review activity yet.' }: {
  events: QCReviewEvent[];
  showInterview?: boolean;
  emptyText?: string;
}) {
  if (events.length === 0) {
    return <Typography variant="body2" color="text.secondary">{emptyText}</Typography>;
  }
  return (
    <Stack spacing={1.25}>
      {events.map((e) => {
        const shift = statusShift(e);
        return (
          <Box key={e.id} sx={{ pl: 1.5, borderLeft: '3px solid', borderColor: 'divider' }}>
            <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
              <Chip size="small" label={e.action.replace(/_/g, ' ')} color={ACTION_COLOR[e.action] ?? 'default'}
                    variant={ACTION_COLOR[e.action] ? 'filled' : 'outlined'}
                    sx={{ textTransform: 'capitalize' }} />
              <Typography variant="body2" sx={{ fontWeight: 600 }}>{describeEvent(e)}</Typography>
              {shift && <Chip size="small" variant="outlined" label={`interview ${shift}`} />}
            </Stack>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
              {e.actor_name ?? (e.action === 'qc_run' ? 'System' : 'Unknown reviewer')}
              {' · '}{formatWhen(e.created_at, e.time_unknown)}
              {showInterview && e.interviewer_id ? ` · ${e.interviewer_id}` : ''}
            </Typography>
            {e.note && <Typography variant="body2" sx={{ mt: 0.25 }}>“{e.note}”</Typography>}
            {e.time_unknown && (
              <Typography variant="caption" color="warning.main" sx={{ display: 'block' }}>
                Reviewed before the audit trail was enabled — reviewer known, time not recorded.
              </Typography>
            )}
          </Box>
        );
      })}
    </Stack>
  );
}

'use client';

import {
  Alert, Box, Button, Card, CardContent, Chip, CircularProgress, LinearProgress, Stack, Typography,
} from '@mui/material';
import { Description, TableChart } from '@mui/icons-material';
import { AuditTimeline } from '@/components/moleculs/fieldwork/AuditTimeline';
import type { AuditReport, QCReviewEvent } from '@/types/fieldwork';

/** Batch-level audit summary: validation coverage, outstanding flags, recent events, downloads. */
export function AuditCard({ report, events, downloading, error, onDownload }: {
  report: AuditReport;
  events: QCReviewEvent[];
  downloading: 'docx' | 'xlsx' | null;
  error?: string | null;
  onDownload: (format: 'docx' | 'xlsx') => void;
}) {
  const c = report.coverage;
  return (
    <Card sx={{ mb: 3 }}><CardContent>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 1, mb: 1 }}>
        <Box>
          <Typography variant="h6">Fieldwork validation audit</Typography>
          <Typography variant="caption" color="text.secondary">
            Supports ISO 20252 fieldwork-validation record-keeping · rules {report.cover.rules_version}
          </Typography>
        </Box>
        <Stack direction="row" spacing={1}>
          <Button size="small" variant="outlined" disabled={!!downloading}
                  startIcon={downloading === 'docx' ? <CircularProgress size={14} /> : <Description />}
                  onClick={() => onDownload('docx')}>Word</Button>
          <Button size="small" variant="outlined" disabled={!!downloading}
                  startIcon={downloading === 'xlsx' ? <CircularProgress size={14} /> : <TableChart />}
                  onClick={() => onDownload('xlsx')}>Excel</Button>
        </Stack>
      </Box>
      {error && <Alert severity="error" sx={{ mb: 1 }}>{error}</Alert>}

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 3, mt: 1 }}>
        <Box>
          <Stack direction="row" spacing={1} sx={{ mb: 1 }} flexWrap="wrap">
            <Chip size="small" color="success" variant="outlined"
                  label={`${c.interviews_checked} of ${c.interviews_received} interviews checked (${c.pct_checked}%)`} />
            <Chip size="small" variant="outlined" label={`${c.flags_confirmed} confirmed · ${c.flags_dismissed} dismissed`} />
          </Stack>
          <Typography variant="body1" sx={{ fontWeight: 600 }}>
            {c.flags_reviewed} of {c.flags_total} flags reviewed
          </Typography>
          <LinearProgress variant="determinate" value={c.pct_flags_reviewed}
                          color={c.validation_complete ? 'success' : 'warning'}
                          sx={{ height: 10, borderRadius: 5, my: 1 }} />
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>
            {c.flagged_interviews_fully_reviewed} of {c.flagged_interviews} flagged interviews fully reviewed
          </Typography>
          <Alert severity={c.validation_complete ? 'success' : 'warning'}>{c.validation_statement}</Alert>
          {c.legacy_reviews_time_unknown > 0 && (
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
              {c.legacy_reviews_time_unknown} flags were reviewed before the audit trail existed (time not recorded).
            </Typography>
          )}
        </Box>
        <Box>
          <Typography variant="subtitle2" gutterBottom>Recent review activity</Typography>
          <AuditTimeline events={events} showInterview />
        </Box>
      </Box>
    </CardContent></Card>
  );
}

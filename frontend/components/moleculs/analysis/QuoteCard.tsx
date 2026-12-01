'use client';

import NextLink from 'next/link';
import { Box, Link as MuiLink, Stack, Typography } from '@mui/material';
import { OpenInNew } from '@mui/icons-material';
import { formatTime } from '@/helpers/transcripts/format';
import type { Citation } from '@/types/analysis';

/** A verbatim participant turn, linked back to its place in the transcript. */
export function QuoteCard({ c, projectId }: { c: Citation; projectId: string }) {
  const href = `/projects/${projectId}/transcripts/${c.transcript_id}?turn=${c.segment_idx}`;
  return (
    <Box sx={{ borderLeft: 3, borderColor: 'primary.main', pl: 1.5, py: 0.5 }}>
      <Typography variant="body2" sx={{ fontStyle: 'italic', lineHeight: 1.6 }}>“{c.text}”</Typography>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mt: 0.5, flexWrap: 'wrap' }}>
        <Typography variant="caption" sx={{ fontWeight: 700 }}>{c.speaker_label}</Typography>
        <Typography variant="caption" color="text.secondary">
          {c.transcript_title}{c.start_sec != null ? ` · ${formatTime(c.start_sec)}` : ''}
        </Typography>
        <MuiLink component={NextLink} href={href} variant="caption"
                 sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.25 }}>
          Open <OpenInNew sx={{ fontSize: 12 }} />
        </MuiLink>
      </Stack>
    </Box>
  );
}

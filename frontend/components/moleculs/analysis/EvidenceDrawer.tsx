'use client';

import { Box, Divider, Drawer, IconButton, Stack, Typography } from '@mui/material';
import { Close } from '@mui/icons-material';
import { QuoteCard } from './QuoteCard';
import type { Citation } from '@/types/analysis';

export interface Evidence {
  eyebrow: string;        // e.g. the question
  title: string;          // e.g. the participant or the key point
  summary?: string;
  citations: Citation[];
}

/** Evidence panel: a claim and the verbatim turns that support it. */
export function EvidenceDrawer({ evidence, projectId, onClose }:
  { evidence: Evidence | null; projectId: string; onClose: () => void }) {
  return (
    <Drawer anchor="right" open={!!evidence} onClose={onClose}
            PaperProps={{ sx: { width: { xs: '100%', sm: 440 } } }}>
      {evidence && (
        <Box sx={{ p: 3 }}>
          <Stack direction="row" justifyContent="space-between" alignItems="flex-start" spacing={1}>
            <Box>
              <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 1.4, display: 'block' }}>
                {evidence.eyebrow}
              </Typography>
              <Typography variant="h6" sx={{ fontWeight: 700, mt: 0.5 }}>{evidence.title}</Typography>
            </Box>
            <IconButton onClick={onClose} aria-label="Close evidence"><Close /></IconButton>
          </Stack>
          {evidence.summary && <Typography sx={{ mt: 2 }}>{evidence.summary}</Typography>}
          <Divider sx={{ my: 2 }} />
          <Typography variant="subtitle2" gutterBottom>
            Evidence · {evidence.citations.length} quote{evidence.citations.length === 1 ? '' : 's'}
          </Typography>
          {evidence.citations.length === 0 ? (
            <Typography variant="body2" color="text.secondary">No supporting quotes.</Typography>
          ) : (
            <Stack spacing={2}>
              {evidence.citations.map((c) => (
                <QuoteCard key={`${c.transcript_id}:${c.segment_idx}`} c={c} projectId={projectId} />
              ))}
            </Stack>
          )}
        </Box>
      )}
    </Drawer>
  );
}

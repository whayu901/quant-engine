'use client';

import { Box, Button, Divider, Drawer, IconButton, Stack, Typography } from '@mui/material';
import { Close, ContentCut } from '@mui/icons-material';
import { SaveClipDialog } from '@/components/moleculs/clips/SaveClipDialog';
import { useCanEdit } from '@/views/clips/logic/useCanEdit';
import { useSaveClip } from '@/views/clips/logic/useSaveClip';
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
  const saver = useSaveClip(projectId);
  const canClip = useCanEdit();
  return (
    <>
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
                <Box key={`${c.transcript_id}:${c.segment_idx}`}>
                  <QuoteCard c={c} projectId={projectId} />
                  {canClip && (
                    <Button size="small" startIcon={<ContentCut />} sx={{ mt: 0.5, ml: 1.5 }}
                            onClick={() => saver.open({
                              transcriptId: c.transcript_id, startIdx: c.segment_idx, endIdx: c.segment_idx,
                              quote: c.text, who: `${c.speaker_label} · ${c.transcript_title}` })}>
                      Save as clip
                    </Button>
                  )}
                </Box>
              ))}
            </Stack>
          )}
        </Box>
      )}
    </Drawer>
    <SaveClipDialog saver={saver} />
    </>
  );
}

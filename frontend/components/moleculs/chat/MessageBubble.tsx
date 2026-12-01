'use client';

import { Box, ButtonBase, Stack, Typography } from '@mui/material';
import { formatTime } from '@/helpers/transcripts/format';
import type { Citation } from '@/types/analysis';

interface Props {
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  pending?: boolean;
  onCite?: (n: number, c: Citation) => void;
}

function Marker({ n, onClick }: { n: number; onClick?: () => void }) {
  return (
    <ButtonBase onClick={onClick} aria-label={`Source ${n}`}
                sx={{ mx: 0.25, px: 0.6, minWidth: 20, height: 18, borderRadius: 1, fontSize: 11, fontWeight: 700,
                      verticalAlign: 'text-top', bgcolor: 'primary.main', color: 'primary.contrastText' }}>
      {n}
    </ButtonBase>
  );
}

/** One chat message. In answers, [n] markers become buttons that open the quoted turn. */
export function MessageBubble({ role, content, citations = [], pending, onCite }: Props) {
  const mine = role === 'user';
  const parts = content.split(/(\[\d{1,3}\])/g);

  return (
    <Box sx={{ display: 'flex', justifyContent: mine ? 'flex-end' : 'flex-start' }}>
      <Box sx={{ maxWidth: { xs: '92%', md: '78%' }, px: 2, py: 1.5, borderRadius: 2.5,
                 bgcolor: mine ? 'primary.main' : 'background.paper', color: mine ? 'primary.contrastText' : 'text.primary',
                 border: mine ? 'none' : '1px solid', borderColor: 'divider', opacity: pending ? 0.7 : 1 }}>
        <Typography variant="body2" component="div" sx={{ whiteSpace: 'pre-wrap', lineHeight: 1.7 }}>
          {parts.map((p, i) => {
            const m = /^\[(\d{1,3})\]$/.exec(p);
            if (m && !mine) {
              const n = Number(m[1]);
              const c = citations[n - 1];
              return c ? <Marker key={i} n={n} onClick={() => onCite?.(n, c)} /> : null;
            }
            return <span key={i}>{p}</span>;
          })}
        </Typography>

        {!mine && citations.length > 0 && (
          <Stack spacing={0.5} sx={{ mt: 1.5, pt: 1, borderTop: '1px solid', borderColor: 'divider' }}>
            {citations.map((c, i) => (
              <ButtonBase key={`${c.transcript_id}:${c.segment_idx}`} onClick={() => onCite?.(i + 1, c)}
                          sx={{ justifyContent: 'flex-start', textAlign: 'left', borderRadius: 1, px: 0.5, py: 0.25,
                                '&:hover': { bgcolor: 'action.hover' } }}>
                <Typography variant="caption" color="text.secondary" noWrap sx={{ maxWidth: '100%' }}>
                  <b>[{i + 1}]</b> {c.speaker_label} · {c.transcript_title}
                  {c.start_sec != null ? ` · ${formatTime(c.start_sec)}` : ''} — “{c.text}”
                </Typography>
              </ButtonBase>
            ))}
          </Stack>
        )}
      </Box>
    </Box>
  );
}

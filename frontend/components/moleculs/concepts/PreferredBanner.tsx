'use client';

import { Box, ButtonBase, Chip, Paper, Stack, Typography } from '@mui/material';
import { EmojiEvents, FormatQuote } from '@mui/icons-material';
import type { Participant } from '@/types/analysis';
import type { Claim, Overall, Preference } from '@/types/concepts';

interface Props {
  overall: Overall;
  participants: Participant[];
  extractive: boolean;
  onClaim: (title: string, claim: Claim) => void;
  onPreference: (p: Preference, who: string) => void;
}

const WRAP = { overflowWrap: 'anywhere' } as const;

/** "Preferred: Konsep B" with reasons, plus who preferred what when participants chose. */
export function PreferredBanner({ overall, participants, extractive, onClaim, onPreference }: Props) {
  const label = (id: string) => participants.find((p) => p.id === id)?.label ?? id;
  const preferred = overall.preferred_label;

  if (!preferred && overall.preferences.length === 0) {
    return (
      <Paper variant="outlined" sx={{ p: 2.5 }}>
        <Typography sx={{ fontWeight: 600 }}>No preferred concept</Typography>
        <Typography variant="body2" color="text.secondary">
          {extractive
            ? 'Extractive mode cannot compare concepts. Add an AI key and re-run to get a preferred concept with reasons.'
            : overall.summary || 'Participants did not clearly favour one concept.'}
        </Typography>
      </Paper>
    );
  }

  return (
    <Paper variant="outlined" sx={{ p: 2.5, borderColor: preferred ? 'success.main' : 'divider', borderWidth: preferred ? 2 : 1 }}>
      <Stack direction="row" spacing={1.5} alignItems="center">
        <EmojiEvents color={preferred ? 'success' : 'disabled'} />
        <Typography variant="h5" sx={{ fontWeight: 700, ...WRAP }}>
          {preferred ? `Preferred: ${preferred}` : 'No single winner'}
        </Typography>
      </Stack>
      {overall.summary && <Typography sx={{ mt: 1.5, lineHeight: 1.7, ...WRAP }}>{overall.summary}</Typography>}

      {overall.reasons.length > 0 && (
        <Stack spacing={0.75} sx={{ mt: 1.5 }}>
          {overall.reasons.map((r, i) => (
            <ButtonBase key={i} onClick={() => onClaim(`Why ${preferred ?? 'this concept'} was preferred`, r)}
                        sx={{ justifyContent: 'space-between', alignItems: 'flex-start', textAlign: 'left', gap: 2, p: 1,
                              borderRadius: 1.5, border: 1, borderColor: 'divider', bgcolor: 'background.paper',
                              '&:hover': { bgcolor: 'action.hover' } }}>
              <Typography variant="body2" sx={{ minWidth: 0, ...WRAP }}>• {r.text}</Typography>
              <Chip size="small" icon={<FormatQuote />} label={r.citations.length} variant="outlined" />
            </ButtonBase>
          ))}
        </Stack>
      )}

      {overall.preferences.length > 0 && (
        <Box sx={{ mt: 2 }}>
          <Typography variant="caption" color="text.secondary">Who preferred what</Typography>
          <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1, mt: 0.5 }}>
            {overall.preferences.map((p) => (
              <Chip key={p.participant_id} clickable onClick={() => onPreference(p, label(p.participant_id))}
                    label={`${label(p.participant_id)} → ${p.concept_label}`} sx={{ maxWidth: '100%' }} />
            ))}
          </Stack>
        </Box>
      )}
    </Paper>
  );
}

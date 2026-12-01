'use client';

import { useEffect, useState } from 'react';
import {
  Alert, Box, Chip, Stack, TextField, ToggleButton, ToggleButtonGroup, Tooltip, Typography,
} from '@mui/material';
import { formatTime, ROLE_LABEL } from '@/helpers/transcripts/format';
import type { Speaker, SpeakerRole } from '@/types/transcripts';

interface SpeakerRow extends Speaker {
  display: string;
  color: string;
}

interface Props {
  speakers: SpeakerRow[];
  disabled?: boolean;
  error?: string | null;
  onChange: (speaker: string, role: SpeakerRole, label?: string | null) => void;
}

function LabelField({ s, disabled, onSave }:
  { s: SpeakerRow; disabled?: boolean; onSave: (label: string) => void }) {
  const [value, setValue] = useState(s.label ?? '');
  useEffect(() => setValue(s.label ?? ''), [s.label]);
  const commit = () => { if ((s.label ?? '') !== value.trim()) onSave(value.trim()); };
  return (
    <TextField size="small" variant="standard" value={value} placeholder={s.speaker} disabled={disabled}
               onChange={(e) => setValue(e.target.value)} onBlur={commit}
               onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); }}
               inputProps={{ 'aria-label': `Display name for ${s.speaker}` }}
               title="Click to rename this speaker"
               sx={{ minWidth: 0, flex: 1,
                     '& input': { fontWeight: 600 },
                     // Unrenamed speakers show their original name as placeholder: keep it readable.
                     '& input::placeholder': { color: 'text.primary', opacity: 0.85 } }} />
  );
}

/** Who is who: mark each speaker as researcher or participant and give them a readable name.
 *  Analysis uses participant speech; researcher turns are kept as context. */
export function SpeakerPanel({ speakers, disabled, error, onChange }: Props) {
  if (speakers.length === 0) {
    return <Typography variant="body2" color="text.secondary">No speaker turns detected.</Typography>;
  }
  return (
    <Stack spacing={1.5}>
      {speakers.map((s) => (
        <Box key={s.speaker} sx={{ borderLeft: 4, borderColor: s.color, pl: 1.5 }}>
          <Stack direction="row" spacing={1} alignItems="center">
            <LabelField s={s} disabled={disabled} onSave={(label) => onChange(s.speaker, s.role, label || null)} />
            {s.role_source === 'guessed' && (
              <Tooltip title="Guessed from the speaker name — confirm or change it">
                <Chip size="small" label="auto" variant="outlined" />
              </Tooltip>
            )}
          </Stack>
          <Stack direction="row" spacing={1} alignItems="center" sx={{ mt: 0.75 }}>
            <ToggleButtonGroup size="small" exclusive value={s.role} disabled={disabled}
                               onChange={(_e, v: SpeakerRole | null) => v && onChange(s.speaker, v)}>
              <ToggleButton value="researcher" sx={{ px: 1, py: 0.25, textTransform: 'none' }}>{ROLE_LABEL.researcher}</ToggleButton>
              <ToggleButton value="participant" sx={{ px: 1, py: 0.25, textTransform: 'none' }}>{ROLE_LABEL.participant}</ToggleButton>
            </ToggleButtonGroup>
            <Typography variant="caption" color="text.secondary">
              {s.turns} turn{s.turns === 1 ? '' : 's'}{s.talk_time_sec > 0 ? ` · ${formatTime(s.talk_time_sec)}` : ''}
            </Typography>
          </Stack>
        </Box>
      ))}
      {error && <Alert severity="error">{error}</Alert>}
    </Stack>
  );
}

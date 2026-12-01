'use client';

import NextLink from 'next/link';
import {
  Alert, Box, Button, Chip, CircularProgress, FormControlLabel, List, ListItemButton, ListItemText,
  Radio, RadioGroup, Stack, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material';
import { PROVIDER_LABEL, type MeetingRecording } from '@/types/integrations';
import { useImportFromMeeting } from '@/views/transcripts/logic/useImportFromMeeting';

interface Props {
  projectId: string;
  method: string;
  language: string;
  onImported: () => void;
}

const fmtDate = (iso?: string | null) =>
  iso ? new Date(iso + (iso.endsWith('Z') ? '' : 'Z')).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : '';
const fmtDuration = (s?: number | null) => (s ? `${Math.max(1, Math.round(s / 60))} min` : '');
const fmtSize = (b?: number | null) => (b ? `${(b / (1024 * 1024)).toFixed(0)} MB` : '');

function RecordingRow({ r, selected, onSelect }: { r: MeetingRecording; selected: boolean; onSelect: () => void }) {
  const meta = [fmtDate(r.start_time), fmtDuration(r.duration_sec), fmtSize(r.size_bytes)].filter(Boolean).join(' · ');
  return (
    <ListItemButton selected={selected} onClick={onSelect} disabled={!r.has_recording && !r.has_transcript && !r.processing}>
      <ListItemText primary={r.title} secondary={meta} />
      <Stack direction="row" spacing={0.5}>
        {r.has_recording && <Chip size="small" label="Recording" />}
        {r.has_transcript && <Chip size="small" variant="outlined" label="Transcript" />}
        {r.processing && <Chip size="small" color="warning" label="Processing" />}
        {!r.has_recording && !r.has_transcript && !r.processing && <Chip size="small" variant="outlined" label="Not recorded" />}
      </Stack>
    </ListItemButton>
  );
}

/** Import an interview from a connected Google Meet / Zoom account. */
export function ImportFromMeetingPanel({ projectId, method, language, onImported }: Props) {
  const vm = useImportFromMeeting(projectId, method, language, onImported);
  const label = PROVIDER_LABEL[vm.provider];

  return (
    <Stack spacing={2}>
      <ToggleButtonGroup exclusive size="small" value={vm.provider} fullWidth
                         onChange={(_e, v) => v && vm.setProvider(v)}>
        <ToggleButton value="google">Google Meet</ToggleButton>
        <ToggleButton value="zoom">Zoom</ToggleButton>
      </ToggleButtonGroup>

      {vm.loading ? <CircularProgress size={24} sx={{ alignSelf: 'center' }} />
        : !vm.configured ? (
          <Alert severity="info">{label} is not set up yet — see integrations-setup (an admin adds the app credentials).</Alert>
        ) : !vm.connected ? (
          <Alert severity="info" action={<Button component={NextLink} href="/settings" size="small">Open Settings</Button>}>
            Connect {label} in Settings to import its recordings.
          </Alert>
        ) : (
          <>
            {vm.recordingsLoading && <CircularProgress size={24} sx={{ alignSelf: 'center' }} />}
            {vm.recordingsError && (
              <Alert severity="error" action={<Button size="small" onClick={vm.refetch}>Retry</Button>}>
                {vm.recordingsError}
              </Alert>
            )}
            {!vm.recordingsLoading && !vm.recordingsError && vm.recordings.length === 0 && (
              <Alert severity="info">No {label} meetings with recordings in the last 30 days{vm.account ? ` for ${vm.account}` : ''}.</Alert>
            )}
            {vm.recordings.length > 0 && (
              <List dense disablePadding sx={{ maxHeight: 260, overflow: 'auto', border: 1, borderColor: 'divider', borderRadius: 1 }}>
                {vm.recordings.map((r) => (
                  <RecordingRow key={r.id} r={r} selected={r.id === vm.selectedId} onSelect={() => vm.select(r.id)} />
                ))}
              </List>
            )}
            {vm.selected && (
              <Box>
                <Typography variant="subtitle2" sx={{ mb: 0.5 }}>What to import</Typography>
                <RadioGroup value={vm.source} onChange={(e) => vm.setSource(e.target.value as 'recording' | 'transcript')}>
                  <FormControlLabel value="recording" disabled={!vm.selected.has_recording} control={<Radio />}
                                    label="The recording — we transcribe it (Bahasa Indonesia supported)" />
                  <FormControlLabel value="transcript" disabled={!vm.selected.has_transcript} control={<Radio />}
                                    label={`${label} transcript — use the platform's own, with its speaker names`} />
                </RadioGroup>
                {vm.selected.processing && (
                  <Alert severity="warning" sx={{ mt: 1 }}>Still being processed by {label}; importing may fail until it is ready.</Alert>
                )}
              </Box>
            )}
            {vm.error && <Alert severity="error">{vm.error}</Alert>}
            <Button variant="contained" onClick={vm.submit} disabled={!vm.canImport}>
              {vm.busy ? 'Importing…' : 'Import'}
            </Button>
          </>
        )}
    </Stack>
  );
}

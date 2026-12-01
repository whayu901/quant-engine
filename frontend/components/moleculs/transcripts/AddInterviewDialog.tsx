'use client';

import { useState } from 'react';
import { useParams } from 'next/navigation';
import {
  Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem,
  Stack, Tab, Tabs, TextField, Typography,
} from '@mui/material';
import { Description, GraphicEq, UploadFile, VideoCall } from '@mui/icons-material';
import { ImportFromMeetingPanel } from '@/components/moleculs/integrations/ImportFromMeetingPanel';
import { LANGUAGE_OPTIONS } from '@/helpers/transcripts/format';
import type { InterviewMethod } from '@/types/transcripts';

export type AddInterviewInput =
  | { kind: 'recording'; file: File; method: InterviewMethod; language: string }
  | { kind: 'text'; file: File; method: InterviewMethod }
  | { kind: 'paste'; title: string; content: string; method: InterviewMethod };

interface Props {
  open: boolean;
  busy: boolean;
  error?: string | null;
  onClose: () => void;
  onSubmit: (input: AddInterviewInput) => void;
}

type Mode = 'recording' | 'text' | 'paste' | 'import';

const RECORDING_ACCEPT = 'audio/*,video/*,.mp3,.wav,.m4a,.aac,.ogg,.flac,.mp4,.mov,.webm,.mkv';
const TEXT_ACCEPT = '.txt,.docx';

/** One dialog for every way an interview gets in: recording, transcript file, or paste. */
export function AddInterviewDialog({ open, busy, error, onClose, onSubmit }: Props) {
  const projectId = String(useParams().projectId ?? '');
  const [mode, setMode] = useState<Mode>('recording');
  const [method, setMethod] = useState<InterviewMethod>('FGD');
  const [language, setLanguage] = useState('id');
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');

  const reset = () => { setFile(null); setTitle(''); setContent(''); };
  const switchMode = (m: Mode) => { setMode(m); reset(); };

  const canSubmit = !busy && (mode === 'paste' ? !!title.trim() && !!content.trim() : !!file);

  const submit = () => {
    if (mode === 'recording' && file) onSubmit({ kind: 'recording', file, method, language });
    else if (mode === 'text' && file) onSubmit({ kind: 'text', file, method });
    else if (mode === 'paste') onSubmit({ kind: 'paste', title: title.trim(), content, method });
  };

  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} fullWidth maxWidth="sm"
            TransitionProps={{ onExited: () => { reset(); setMode('recording'); } }}>
      <DialogTitle>Add interview</DialogTitle>
      <Tabs value={mode} onChange={(_e, v) => switchMode(v)} sx={{ px: 3 }} variant="fullWidth">
        <Tab value="recording" icon={<GraphicEq />} iconPosition="start" label="Recording" />
        <Tab value="text" icon={<UploadFile />} iconPosition="start" label="Transcript file" />
        <Tab value="paste" icon={<Description />} iconPosition="start" label="Paste text" />
        <Tab value="import" icon={<VideoCall />} iconPosition="start" label="Meet / Zoom" />
      </Tabs>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          <Stack direction="row" spacing={2}>
            <TextField select label="Method" value={method} fullWidth
                       onChange={(e) => setMethod(e.target.value as InterviewMethod)}>
              <MenuItem value="FGD">FGD (group)</MenuItem>
              <MenuItem value="IDI">IDI (in-depth interview)</MenuItem>
              <MenuItem value="other">Other</MenuItem>
            </TextField>
            {(mode === 'recording' || mode === 'import') && (
              <TextField select label="Language" value={language} fullWidth
                         onChange={(e) => setLanguage(e.target.value)}>
                {LANGUAGE_OPTIONS.map((o) => <MenuItem key={o.value || 'auto'} value={o.value}>{o.label}</MenuItem>)}
              </TextField>
            )}
          </Stack>

          {mode === 'import' ? (
            <ImportFromMeetingPanel projectId={projectId} method={method} language={language} onImported={onClose} />
          ) : mode !== 'paste' ? (
            <Box sx={{ border: '1px dashed', borderColor: 'divider', borderRadius: 2, p: 3, textAlign: 'center' }}>
              <Button variant="outlined" component="label" disabled={busy}>
                {file ? 'Choose another file' : 'Choose file'}
                <input hidden type="file" accept={mode === 'recording' ? RECORDING_ACCEPT : TEXT_ACCEPT}
                       onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              </Button>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                {file
                  ? `${file.name} · ${(file.size / (1024 * 1024)).toFixed(1)} MB`
                  : mode === 'recording'
                    ? 'Audio or video, up to 500 MB. Speakers are separated automatically.'
                    : '.txt or .docx. Lines like "MODERATOR: …" become speaker turns.'}
              </Typography>
            </Box>
          ) : (
            <>
              <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} fullWidth
                         placeholder="e.g. FGD 1 — Ibu rumah tangga, Jakarta" />
              <TextField label="Transcript" value={content} onChange={(e) => setContent(e.target.value)}
                         fullWidth multiline minRows={8}
                         placeholder={'MODERATOR: Terima kasih sudah hadir...\nR1: Menurut saya...'} />
            </>
          )}

          {error && <Alert severity="error">{error}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancel</Button>
        {mode !== 'import' && (
          <Button variant="contained" onClick={submit} disabled={!canSubmit}>
            {busy ? 'Uploading…' : mode === 'recording' ? 'Upload & transcribe' : 'Add'}
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
}

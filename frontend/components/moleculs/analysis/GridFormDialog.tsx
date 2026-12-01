'use client';

import { useEffect, useState } from 'react';
import {
  Alert, Button, Checkbox, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel,
  FormGroup, Stack, TextField, Typography,
} from '@mui/material';
import type { Transcript } from '@/types/transcripts';

export interface GridFormValues {
  name: string;
  questions: string[];
  transcriptIds: string[];
}

interface Props {
  open: boolean;
  mode: 'create' | 'edit';
  busy: boolean;
  error?: string | null;
  /** Ready interviews to choose from (create only). */
  interviews?: Transcript[];
  initial?: Partial<GridFormValues>;
  onClose: () => void;
  onSubmit: (v: GridFormValues) => void;
}

const MAX_QUESTIONS = 20;
const toLines = (text: string) => text.split('\n').map((l) => l.trim()).filter(Boolean);

/** Name + research questions (one per line) + which interviews to include. */
export function GridFormDialog({ open, mode, busy, error, interviews = [], initial, onClose, onSubmit }: Props) {
  const [name, setName] = useState('');
  const [questionsText, setQuestionsText] = useState('');
  const [selected, setSelected] = useState<string[]>([]);

  useEffect(() => {
    if (!open) return;
    setName(initial?.name ?? '');
    setQuestionsText((initial?.questions ?? []).join('\n'));
    setSelected(initial?.transcriptIds ?? interviews.map((t) => t.id));
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps -- reset only when opened

  const questions = toLines(questionsText);
  const tooMany = questions.length > MAX_QUESTIONS;
  const canSubmit = !busy && !!name.trim() && questions.length > 0 && !tooMany
    && (mode === 'edit' || selected.length > 0);

  const toggle = (id: string) =>
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} fullWidth maxWidth="sm">
      <DialogTitle>{mode === 'create' ? 'New analysis grid' : 'Edit analysis grid'}</DialogTitle>
      <DialogContent>
        <Stack spacing={2.5} sx={{ mt: 1 }}>
          <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} fullWidth autoFocus
                     placeholder="e.g. Perilaku beli teh kemasan" />
          <TextField label="Research questions — one per line" value={questionsText}
                     onChange={(e) => setQuestionsText(e.target.value)} fullWidth multiline minRows={5}
                     error={tooMany}
                     helperText={tooMany ? `At most ${MAX_QUESTIONS} questions` :
                       `${questions.length} question${questions.length === 1 ? '' : 's'}. Each becomes a column; every participant gets an answer with quotes.`}
                     placeholder={'Di mana responden biasanya membeli teh kemasan?\nBagaimana persepsi mereka soal harga?\nApa pendapat mereka tentang desain kemasan?'} />
          {mode === 'edit' && (
            <Alert severity="info">Changing the questions clears the current results; the grid runs again.</Alert>
          )}
          {mode === 'create' && (
            <div>
              <Typography variant="subtitle2" gutterBottom>Interviews ({selected.length} of {interviews.length})</Typography>
              {interviews.length === 0 ? (
                <Alert severity="warning">No ready interviews in this project yet.</Alert>
              ) : (
                <FormGroup sx={{ maxHeight: 200, overflow: 'auto', pl: 0.5 }}>
                  {interviews.map((t) => (
                    <FormControlLabel key={t.id} label={`${t.title} · ${t.method}`}
                                      control={<Checkbox size="small" checked={selected.includes(t.id)}
                                                         onChange={() => toggle(t.id)} />} />
                  ))}
                </FormGroup>
              )}
            </div>
          )}
          {error && <Alert severity="error">{error}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancel</Button>
        <Button variant="contained" disabled={!canSubmit}
                onClick={() => onSubmit({ name: name.trim(), questions, transcriptIds: selected })}>
          {busy ? 'Saving…' : mode === 'create' ? 'Create & analyse' : 'Save & re-run'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

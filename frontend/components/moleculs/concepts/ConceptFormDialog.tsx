'use client';

import { useEffect, useState } from 'react';
import {
  Alert, Autocomplete, Box, Button, Checkbox, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  FormControlLabel, FormGroup, IconButton, Paper, Stack, TextField, Tooltip, Typography,
} from '@mui/material';
import { Add, ArrowDownward, ArrowUpward, DeleteOutline } from '@mui/icons-material';
import type { Transcript } from '@/types/transcripts';
import type { ConceptInput } from '@/types/concepts';

export interface ConceptFormValues {
  name: string;
  concepts: ConceptInput[];
  dimensions: string[];
  transcriptIds: string[];
}

interface Props {
  open: boolean;
  mode: 'create' | 'edit';
  busy: boolean;
  error?: string | null;
  /** Ready interviews to choose from. */
  interviews: Transcript[];
  initial?: Partial<ConceptFormValues>;
  onClose: () => void;
  onSubmit: (v: ConceptFormValues) => void;
}

export const DEFAULT_DIMENSIONS = ['Appeal', 'Clarity', 'Believability', 'Uniqueness', 'Purchase intent'];
const MAX_CONCEPTS = 8;
const blank = (n: number): ConceptInput => ({ label: `Konsep ${String.fromCharCode(64 + n)}`, description: '', aliases: [] });

/** Name + concepts (label, what the moderator showed, aliases people may say) + dimensions + interviews. */
export function ConceptFormDialog({ open, mode, busy, error, interviews, initial, onClose, onSubmit }: Props) {
  const [name, setName] = useState('');
  const [concepts, setConcepts] = useState<ConceptInput[]>([]);
  const [dimensions, setDimensions] = useState<string[]>(DEFAULT_DIMENSIONS);
  const [selected, setSelected] = useState<string[]>([]);

  useEffect(() => {
    if (!open) return;
    setName(initial?.name ?? '');
    setConcepts(initial?.concepts?.length ? initial.concepts.map((c) => ({ ...c })) : [blank(1), blank(2)]);
    setDimensions(initial?.dimensions ?? DEFAULT_DIMENSIONS);
    setSelected(initial?.transcriptIds ?? interviews.map((t) => t.id));
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps -- reset only when opened

  const patch = (i: number, p: Partial<ConceptInput>) =>
    setConcepts((cs) => cs.map((c, j) => (j === i ? { ...c, ...p } : c)));
  const move = (i: number, d: -1 | 1) => setConcepts((cs) => {
    const j = i + d;
    if (j < 0 || j >= cs.length) return cs;
    const next = [...cs];
    [next[i], next[j]] = [next[j], next[i]];
    return next;
  });
  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  const labels = concepts.map((c) => c.label.trim().toLowerCase());
  const duplicate = new Set(labels).size !== labels.length;
  const canSubmit = !busy && !!name.trim() && concepts.length > 0 && labels.every(Boolean) && !duplicate
    && selected.length > 0;

  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} fullWidth maxWidth="md">
      <DialogTitle>{mode === 'create' ? 'New concept test' : 'Edit concept test'}</DialogTitle>
      <DialogContent>
        <Stack spacing={2.5} sx={{ mt: 1 }}>
          <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} fullWidth autoFocus
                     placeholder="e.g. Tes konsep teh kemasan baru" />

          <Box>
            <Typography variant="subtitle2" gutterBottom>Concepts shown to participants</Typography>
            <Stack spacing={1.5}>
              {concepts.map((c, i) => (
                <Paper key={i} variant="outlined" sx={{ p: 1.5 }}>
                  <Stack direction="row" spacing={1} alignItems="flex-start">
                    <Stack spacing={1.5} sx={{ flex: 1, minWidth: 0 }}>
                      <TextField size="small" label="Label" value={c.label} fullWidth
                                 onChange={(e) => patch(i, { label: e.target.value })}
                                 error={!c.label.trim() || (duplicate && labels.indexOf(labels[i]) !== i)}
                                 helperText="How the moderator (and participants) called it, e.g. Konsep A" />
                      <TextField size="small" label="What was shown" value={c.description} fullWidth multiline minRows={2}
                                 onChange={(e) => patch(i, { description: e.target.value })}
                                 placeholder="e.g. Teh dalam kemasan pouch 250 ml, harga Rp 6.000" />
                      <Autocomplete multiple freeSolo size="small" options={[]} value={c.aliases}
                                    onChange={(_e, v) => patch(i, { aliases: v.map((x) => String(x).trim()).filter(Boolean) })}
                                    renderTags={(v, getTagProps) => v.map((o, k) => {
                                      const { key, ...rest } = getTagProps({ index: k });
                                      return <Chip key={key} size="small" label={o} {...rest} />;
                                    })}
                                    renderInput={(p) => (
                                      <TextField {...p} label="Other words people may use (press Enter)"
                                                 placeholder="e.g. yang hijau, kemasan pouch" />
                                    )} />
                    </Stack>
                    <Stack>
                      <Tooltip title="Move up"><span>
                        <IconButton size="small" disabled={i === 0} onClick={() => move(i, -1)}><ArrowUpward fontSize="small" /></IconButton>
                      </span></Tooltip>
                      <Tooltip title="Move down"><span>
                        <IconButton size="small" disabled={i === concepts.length - 1} onClick={() => move(i, 1)}><ArrowDownward fontSize="small" /></IconButton>
                      </span></Tooltip>
                      <Tooltip title="Remove concept"><span>
                        <IconButton size="small" disabled={concepts.length === 1}
                                    onClick={() => setConcepts((cs) => cs.filter((_, j) => j !== i))}><DeleteOutline fontSize="small" /></IconButton>
                      </span></Tooltip>
                    </Stack>
                  </Stack>
                </Paper>
              ))}
            </Stack>
            <Button size="small" startIcon={<Add />} sx={{ mt: 1 }} disabled={concepts.length >= MAX_CONCEPTS}
                    onClick={() => setConcepts((cs) => [...cs, blank(cs.length + 1)])}>
              Add concept
            </Button>
            {duplicate && <Alert severity="warning" sx={{ mt: 1 }}>Concept labels must be different.</Alert>}
          </Box>

          <Autocomplete multiple freeSolo options={DEFAULT_DIMENSIONS} value={dimensions}
                        onChange={(_e, v) => setDimensions(v.map((x) => String(x).trim()).filter(Boolean))}
                        renderTags={(v, getTagProps) => v.map((o, k) => {
                          const { key, ...rest } = getTagProps({ index: k });
                          return <Chip key={key} size="small" label={o} {...rest} />;
                        })}
                        renderInput={(p) => (
                          <TextField {...p} label="Rate each concept on (inferred from what people said)"
                                     helperText="Optional. Ratings are 1-5 and only given when the participant's words support them." />
                        )} />

          <div>
            <Typography variant="subtitle2" gutterBottom>Interviews ({selected.length} of {interviews.length})</Typography>
            {interviews.length === 0 ? (
              <Alert severity="warning">No ready interviews in this project yet.</Alert>
            ) : (
              <FormGroup sx={{ maxHeight: 180, overflow: 'auto', pl: 0.5 }}>
                {interviews.map((t) => (
                  <FormControlLabel key={t.id} label={`${t.title} · ${t.method}`}
                                    control={<Checkbox size="small" checked={selected.includes(t.id)} onChange={() => toggle(t.id)} />} />
                ))}
              </FormGroup>
            )}
          </div>

          {mode === 'edit' && (
            <Alert severity="info">Changing concepts, dimensions or interviews clears the current results; the test runs again.</Alert>
          )}
          {error && <Alert severity="error">{error}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancel</Button>
        <Button variant="contained" disabled={!canSubmit}
                onClick={() => onSubmit({
                  name: name.trim(),
                  concepts: concepts.map((c) => ({ ...c, label: c.label.trim(), description: c.description.trim() })),
                  dimensions, transcriptIds: selected })}>
          {busy ? 'Saving…' : mode === 'create' ? 'Create & analyse' : 'Save'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

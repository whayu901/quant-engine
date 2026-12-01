'use client';

import { useEffect, useState } from 'react';
import {
  Alert, Autocomplete, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, TextField,
} from '@mui/material';
import type { Clip } from '@/types/clips';

interface Props {
  clip: Clip | null;
  busy: boolean;
  error?: string | null;
  onClose: () => void;
  onSubmit: (v: { title: string; note: string; tags: string[] }) => void;
}

export function EditClipDialog({ clip, busy, error, onClose, onSubmit }: Props) {
  const [title, setTitle] = useState('');
  const [note, setNote] = useState('');
  const [tags, setTags] = useState<string[]>([]);

  useEffect(() => {
    if (clip) { setTitle(clip.title); setNote(clip.note ?? ''); setTags(clip.tags); }
  }, [clip]);

  return (
    <Dialog open={!!clip} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle>Edit clip</DialogTitle>
      <DialogContent>
        <TextField label="Title" fullWidth margin="normal" value={title} onChange={(e) => setTitle(e.target.value)}
                   inputProps={{ maxLength: 200 }} />
        <TextField label="Note" fullWidth margin="normal" multiline minRows={2} value={note}
                   onChange={(e) => setNote(e.target.value)} />
        <Autocomplete multiple freeSolo options={[]} value={tags} onChange={(_e, v) => setTags(v as string[])}
                      renderTags={(v, getProps) => v.map((t, i) => <Chip size="small" label={t} {...getProps({ index: i })} key={t} />)}
                      renderInput={(p) => <TextField {...p} label="Tags" margin="normal" />} />
        {error && <Alert severity="error" sx={{ mt: 1 }}>{error}</Alert>}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={busy || !title.trim()} onClick={() => onSubmit({ title, note, tags })}>
          {busy ? 'Saving…' : 'Save'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

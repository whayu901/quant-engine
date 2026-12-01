'use client';

import { useEffect, useState } from 'react';
import {
  Alert, Autocomplete, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Snackbar,
  TextField, Typography,
} from '@mui/material';
import type { SaveClip } from '@/views/clips/logic/useSaveClip';

/** Title / note / tags for a new clip, plus the "saved" toast. Driven by `useSaveClip`. */
export function SaveClipDialog({ saver }: { saver: SaveClip }) {
  const { target } = saver;
  const [title, setTitle] = useState('');
  const [note, setNote] = useState('');
  const [tags, setTags] = useState<string[]>([]);

  useEffect(() => {
    if (target) { setTitle(''); setNote(''); setTags([]); }
  }, [target]);

  return (
    <>
      <Dialog open={!!target} onClose={saver.close} fullWidth maxWidth="sm">
        <DialogTitle>Save clip</DialogTitle>
        <DialogContent>
          {target && (
            <Box sx={{ borderLeft: 3, borderColor: 'primary.main', pl: 1.5, py: 0.5, my: 1, maxHeight: 180, overflow: 'auto' }}>
              <Typography variant="caption" sx={{ fontWeight: 700 }}>{target.who}</Typography>
              <Typography variant="body2" sx={{ fontStyle: 'italic', whiteSpace: 'pre-wrap', lineHeight: 1.6 }}>
                “{target.quote}”
              </Typography>
            </Box>
          )}
          <TextField label="Title" fullWidth margin="normal" value={title} onChange={(e) => setTitle(e.target.value)}
                     placeholder="Defaults to the first words of the quote" inputProps={{ maxLength: 200 }} />
          <TextField label="Note" fullWidth margin="normal" multiline minRows={2} value={note}
                     onChange={(e) => setNote(e.target.value)} placeholder="Why this moment matters (optional)" />
          <Autocomplete multiple freeSolo options={[]} value={tags} onChange={(_e, v) => setTags(v as string[])}
                        renderTags={(v, getProps) => v.map((t, i) => <Chip size="small" label={t} {...getProps({ index: i })} key={t} />)}
                        renderInput={(p) => <TextField {...p} label="Tags" margin="normal"
                                                       helperText="Type a tag and press Enter" />} />
          {saver.error && <Alert severity="error" sx={{ mt: 1 }}>{saver.error}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={saver.close}>Cancel</Button>
          <Button variant="contained" disabled={saver.busy}
                  onClick={() => saver.submit({ title, note, tags })}>
            {saver.busy ? 'Saving…' : 'Save clip'}
          </Button>
        </DialogActions>
      </Dialog>

      <Snackbar open={!!saver.toast} autoHideDuration={5000} onClose={saver.closeToast}
                anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}>
        <Alert severity="success" variant="filled" onClose={saver.closeToast}>{saver.toast}</Alert>
      </Snackbar>
    </>
  );
}

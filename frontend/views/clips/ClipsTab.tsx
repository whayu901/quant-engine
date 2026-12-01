'use client';

import { useEffect, useState } from 'react';
import {
  Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle,
  MenuItem, Paper, Stack, TextField, Typography,
} from '@mui/material';
import { Movie, PlaylistAdd } from '@mui/icons-material';
import { PageLoader } from '@/components/layouts/AppShell';
import { ClipCard } from '@/components/moleculs/clips/ClipCard';
import { EditClipDialog } from '@/components/moleculs/clips/EditClipDialog';
import { REEL_STATUS_LABEL } from '@/helpers/clips/format';
import { useClipsTab } from './logic/useClipsTab';

/** Project -> Clips tab: all saved clips, plus the project's highlight reels. */
export function ClipsTab({ projectId }: { projectId: string }) {
  const vm = useClipsTab(projectId);
  const [reelTitle, setReelTitle] = useState('');
  useEffect(() => { if (vm.reelDialog.open) setReelTitle(''); }, [vm.reelDialog.open]);

  if (vm.loading) return <PageLoader />;
  if (vm.error) return <Alert severity="error">{vm.error.message}</Alert>;

  return (
    <Box>
      {vm.totalClips === 0 ? (
        <Paper variant="outlined" sx={{ textAlign: 'center', py: 8, px: 2 }}>
          <Movie sx={{ fontSize: 56, color: 'text.disabled', mb: 1 }} />
          <Typography variant="h6" gutterBottom>No clips yet</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 520, mx: 'auto' }}>
            Open an interview, tick the turns you want to keep and press “Save clip” (or use “Save as clip”
            on a quote in an analysis or chat answer). Then combine clips into a highlight reel for your client.
          </Typography>
        </Paper>
      ) : (
        <>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems={{ md: 'center' }} sx={{ mb: 2 }}>
            <TextField select size="small" label="Interview" value={vm.interview} sx={{ minWidth: 220 }}
                       onChange={(e) => vm.setInterview(e.target.value)}>
              <MenuItem value="">All interviews</MenuItem>
              {vm.interviews.map(([id, title]) => <MenuItem key={id} value={id}>{title}</MenuItem>)}
            </TextField>
            <Stack direction="row" spacing={0.5} sx={{ flexWrap: 'wrap', rowGap: 0.5, flex: 1 }}>
              {vm.tags.map((t) => (
                <Chip key={t} size="small" label={t} color={vm.tag === t ? 'primary' : 'default'}
                      onClick={() => vm.setTag(vm.tag === t ? null : t)} />
              ))}
            </Stack>
            {vm.canEdit && (
              <Stack direction="row" spacing={1} alignItems="center">
                <Button size="small" onClick={vm.selected.length ? vm.clearSelection : vm.selectAllVisible}>
                  {vm.selected.length ? 'Clear selection' : 'Select all'}
                </Button>
                <Button variant="contained" startIcon={<PlaylistAdd />} disabled={vm.selected.length === 0}
                        onClick={vm.reelDialog.openDialog}>
                  Create highlight reel{vm.selected.length ? ` (${vm.selected.length})` : ''}
                </Button>
              </Stack>
            )}
          </Stack>

          {vm.clips.length === 0 ? (
            <Typography color="text.secondary" sx={{ py: 4, textAlign: 'center' }}>No clips match these filters.</Typography>
          ) : (
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: '1fr 1fr' }, gap: 2, alignItems: 'start' }}>
              {vm.clips.map((c) => (
                <ClipCard key={c.id} clip={c} projectId={projectId} canEdit={vm.canEdit}
                          selected={vm.isSelected(c.id)} onSelect={vm.canEdit ? (on) => vm.toggle(c.id, on) : undefined}
                          onEdit={() => vm.edit(c)} onDelete={() => vm.askDelete(c)} />
              ))}
            </Box>
          )}
        </>
      )}

      {vm.reels.length > 0 && (
        <Box sx={{ mt: 4 }}>
          <Typography variant="h6" sx={{ mb: 1 }}>Highlight reels</Typography>
          <Stack spacing={1}>
            {vm.reels.map((r) => (
              <Paper key={r.id} variant="outlined" onClick={() => vm.openReel(r.id)}
                     sx={{ p: 1.5, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 2, '&:hover': { bgcolor: 'action.hover' } }}>
                <Typography sx={{ fontWeight: 600, flex: 1 }}>{r.title}</Typography>
                <Typography variant="caption" color="text.secondary">{r.clip_count} clip{r.clip_count === 1 ? '' : 's'}</Typography>
                <Chip size="small" label={REEL_STATUS_LABEL[r.status]}
                      color={r.status === 'ready' ? 'success' : r.status === 'failed' ? 'error' : 'default'} />
              </Paper>
            ))}
          </Stack>
        </Box>
      )}

      <EditClipDialog clip={vm.editing} busy={vm.savingEdit} error={vm.editError}
                      onClose={() => vm.edit(null)} onSubmit={vm.saveEdit} />

      <Dialog open={!!vm.deleting} onClose={vm.cancelDelete}>
        <DialogTitle>Delete “{vm.deleting?.title}”?</DialogTitle>
        <DialogContent>
          <DialogContentText>The clip is removed from any highlight reel that uses it.</DialogContentText>
          {vm.deleteError && <Alert severity="error" sx={{ mt: 2 }}>{vm.deleteError}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={vm.cancelDelete}>Cancel</Button>
          <Button color="error" variant="contained" disabled={vm.deletingBusy} onClick={vm.confirmDelete}>Delete</Button>
        </DialogActions>
      </Dialog>

      <Dialog open={vm.reelDialog.open} onClose={vm.reelDialog.close} fullWidth maxWidth="xs">
        <DialogTitle>Create highlight reel</DialogTitle>
        <DialogContent>
          <TextField autoFocus fullWidth margin="normal" label="Reel title" value={reelTitle}
                     onChange={(e) => setReelTitle(e.target.value)} inputProps={{ maxLength: 200 }} />
          <Typography variant="caption" color="text.secondary">
            {vm.selected.length} clip{vm.selected.length === 1 ? '' : 's'}, in the order you ticked them. You can reorder afterwards.
          </Typography>
          {vm.reelDialog.error && <Alert severity="error" sx={{ mt: 2 }}>{vm.reelDialog.error}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={vm.reelDialog.close}>Cancel</Button>
          <Button variant="contained" disabled={vm.reelDialog.busy || !reelTitle.trim()}
                  onClick={() => vm.reelDialog.submit(reelTitle.trim())}>Create</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

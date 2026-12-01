'use client';

import {
  Alert, Autocomplete, Box, Breadcrumbs, Button, Chip, Dialog, DialogActions, DialogContent, DialogContentText,
  DialogTitle, FormControlLabel, IconButton, LinearProgress, Link as MuiLink, Paper, Stack, Switch, TextField, Tooltip, Typography,
} from '@mui/material';
import { ArrowDownward, ArrowUpward, Download, DeleteOutline, Movie, RemoveCircleOutline } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { ClipCard } from '@/components/moleculs/clips/ClipCard';
import { ReelPreview } from '@/components/moleculs/clips/ReelPreview';
import { REEL_STATUS_LABEL } from '@/helpers/clips/format';
import { formatTime } from '@/helpers/transcripts/format';
import { useReelView } from './logic/useReelView';

export function ReelView() {
  const vm = useReelView();

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.error || !vm.reel) {
    return <AppShell><Alert severity="error">{vm.error?.message ?? 'Reel not found.'}</Alert></AppShell>;
  }
  const r = vm.reel;

  return (
    <AppShell>
      <Breadcrumbs sx={{ mb: 1 }}>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProjects}>Projects</MuiLink>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProject}>{vm.projectName}</MuiLink>
        <Typography color="text.primary">{r.title}</Typography>
      </Breadcrumbs>

      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} alignItems={{ md: 'center' }} sx={{ mb: 3 }}>
        <TextField variant="standard" value={vm.title} disabled={vm.locked}
                   onChange={(e) => vm.setTitle(e.target.value)} onBlur={vm.saveTitle}
                   onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); }}
                   InputProps={{ sx: { fontSize: 28, fontWeight: 700 } }} sx={{ flex: 1 }}
                   inputProps={{ 'aria-label': 'Reel title', maxLength: 200 }} />
        <Chip icon={<Movie />} label={`${r.clip_count} clip${r.clip_count === 1 ? '' : 's'} · ${formatTime(r.duration_sec) || '0:00'}`}
              variant="outlined" />
        <Chip label={REEL_STATUS_LABEL[r.status]} color={r.status === 'ready' ? 'success' : r.status === 'failed' ? 'error' : 'default'} />
        {vm.canEdit && (
          <Tooltip title="Delete reel (clips are kept)">
            <IconButton onClick={vm.askDelete}><DeleteOutline /></IconButton>
          </Tooltip>
        )}
      </Stack>

      {vm.updateError && <Alert severity="error" sx={{ mb: 2 }}>{vm.updateError}</Alert>}

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', lg: '1fr 420px' }, gap: 3, alignItems: 'start' }}>
        {/* Left: ordered clips */}
        <Stack spacing={1.5}>
          {vm.clips.length === 0 && (
            <Paper variant="outlined" sx={{ p: 4, textAlign: 'center' }}>
              <Typography color="text.secondary">This reel has no clips yet. Add some below.</Typography>
            </Paper>
          )}
          {vm.clips.map((c, i) => (
            <Box key={`${c.id}-${i}`} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
              <Typography sx={{ width: 24, pt: 2, fontWeight: 700, color: 'text.secondary', textAlign: 'right' }}>{i + 1}</Typography>
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <ClipCard clip={c} projectId={vm.projectId} canEdit={false} compact />
              </Box>
              {vm.canEdit && (
                <Stack>
                  <IconButton size="small" aria-label="Move up" disabled={vm.locked || i === 0} onClick={() => vm.moveUp(i)}>
                    <ArrowUpward fontSize="small" />
                  </IconButton>
                  <IconButton size="small" aria-label="Move down" disabled={vm.locked || i === vm.clips.length - 1} onClick={() => vm.moveDown(i)}>
                    <ArrowDownward fontSize="small" />
                  </IconButton>
                  <IconButton size="small" aria-label="Remove from reel" disabled={vm.locked} onClick={() => vm.removeAt(i)}>
                    <RemoveCircleOutline fontSize="small" />
                  </IconButton>
                </Stack>
              )}
            </Box>
          ))}

          {vm.canEdit && vm.addable.length > 0 && (
            <Autocomplete options={vm.addable} disabled={vm.locked} value={null} blurOnSelect
                          getOptionLabel={(c) => `${c.title} · ${c.transcript_title}`}
                          onChange={(_e, c) => { if (c) vm.addClip(c.id); }}
                          renderInput={(p) => <TextField {...p} size="small" label="Add a clip" />} />
          )}
        </Stack>

        {/* Right: preview + render */}
        <Stack spacing={2} sx={{ position: { lg: 'sticky' }, top: { lg: 88 } }}>
          <ReelPreview clips={vm.clips} />

          <Paper variant="outlined" sx={{ p: 2 }}>
            <Typography variant="subtitle2" gutterBottom>Render &amp; download</Typography>
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1.5 }}>
              One MP4 with a title card, and each clip captioned with its speaker and interview.
            </Typography>
            {vm.canEdit && (
              <Box sx={{ mb: 1.5 }}>
                <FormControlLabel
                  control={<Switch size="small" checked={vm.maskPii} disabled={vm.rendering || vm.renderBusy}
                                   onChange={(e) => vm.setMaskPii(e.target.checked)} />}
                  label={<Typography variant="body2">Mask personal data in cards and captions</Typography>} />
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', ml: 5.5 }}>
                  Names, phone numbers and IDs on screen become placeholders (UU PDP). The audio is not changed:
                  names spoken in the audio are not bleeped.
                </Typography>
              </Box>
            )}
            {vm.rendering && (
              <Box sx={{ mb: 1.5 }}>
                <LinearProgress />
                <Typography variant="caption" color="text.secondary">Rendering… this can take a minute or two. You can leave this page.</Typography>
              </Box>
            )}
            {r.status === 'failed' && <Alert severity="error" sx={{ mb: 1.5 }}>Render failed: {r.error || 'unknown error'}</Alert>}
            {vm.renderError && <Alert severity="error" sx={{ mb: 1.5 }}>{vm.renderError}</Alert>}
            {vm.downloadError && <Alert severity="error" sx={{ mb: 1.5 }}>{vm.downloadError}</Alert>}
            <Stack direction="row" spacing={1}>
              {vm.canEdit && (
                <Button variant="contained" disabled={vm.rendering || vm.renderBusy || vm.clips.length === 0} onClick={vm.render}>
                  {r.status === 'ready' ? 'Render again' : r.status === 'failed' ? 'Retry render' : 'Render reel'}
                </Button>
              )}
              <Button startIcon={<Download />} variant="outlined" disabled={!r.download_ready || vm.downloading}
                      onClick={vm.download}>
                {vm.downloading ? 'Preparing…' : 'Download MP4'}
              </Button>
            </Stack>
          </Paper>
        </Stack>
      </Box>

      <Dialog open={vm.confirmDelete} onClose={vm.cancelDelete}>
        <DialogTitle>Delete “{r.title}”?</DialogTitle>
        <DialogContent><DialogContentText>The reel is deleted. The clips stay in the project.</DialogContentText></DialogContent>
        <DialogActions>
          <Button onClick={vm.cancelDelete}>Cancel</Button>
          <Button color="error" variant="contained" disabled={vm.deleting} onClick={vm.deleteReel}>Delete</Button>
        </DialogActions>
      </Dialog>
    </AppShell>
  );
}

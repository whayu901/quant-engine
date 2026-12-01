'use client';

import {
  Alert, Box, Breadcrumbs, Button, Card, CardContent, Chip, CircularProgress, FormControlLabel,
  InputAdornment, Link as MuiLink, Stack, Switch, TextField, Typography,
} from '@mui/material';
import { ContentCut, Search } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { SaveClipDialog } from '@/components/moleculs/clips/SaveClipDialog';
import { SegmentList } from '@/components/moleculs/transcripts/SegmentList';
import { TranscriptVariantToggle } from '@/components/moleculs/transcripts/TranscriptVariantToggle';
import { SpeakerPanel } from '@/components/moleculs/transcripts/SpeakerPanel';
import { TranscriptStatusChip } from '@/components/moleculs/transcripts/TranscriptStatusChip';
import { formatTime } from '@/helpers/transcripts/format';
import { useTranscriptView } from './logic/useTranscriptView';

export function TranscriptView() {
  const vm = useTranscriptView();

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.error || !vm.transcript) {
    return <AppShell><Alert severity="error">{vm.error?.message ?? 'Transcript not found.'}</Alert></AppShell>;
  }
  const t = vm.transcript;

  return (
    <AppShell>
      <Breadcrumbs sx={{ mb: 1 }}>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProjects}>Projects</MuiLink>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProject}>{vm.projectName}</MuiLink>
        <Typography color="text.primary">{t.title}</Typography>
      </Breadcrumbs>

      <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 3, flexWrap: 'wrap', rowGap: 1 }}>
        <Typography variant="h4" sx={{ fontWeight: 700 }}>{t.title}</Typography>
        <TranscriptStatusChip transcript={t} />
        <Chip size="small" variant="outlined" label={t.method} />
        {t.language && <Chip size="small" variant="outlined" label={t.language.toUpperCase()} />}
        {t.media?.duration_sec ? <Chip size="small" variant="outlined" label={formatTime(t.media.duration_sec)} /> : null}
      </Stack>

      {vm.transcribing && (
        <Alert severity="info" icon={<CircularProgress size={18} />} sx={{ mb: 3 }}>
          Transcribing and separating speakers… this page updates automatically.
        </Alert>
      )}
      {t.transcription_status === 'error' && (
        <Alert severity="error" sx={{ mb: 3 }}>Transcription failed: {t.transcription_error || 'unknown error'}</Alert>
      )}

      {!vm.transcribing && (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '320px 1fr' }, gap: 3, alignItems: 'start' }}>
          {/* Left: recording + speakers (sticky on desktop) */}
          <Stack spacing={3} sx={{ position: { md: 'sticky' }, top: { md: 88 } }}>
            {vm.hasMedia && (
              <Card variant="outlined"><CardContent>
                <Typography variant="subtitle2" gutterBottom>Recording</Typography>
                {vm.recordingLoading && <Box sx={{ py: 2, textAlign: 'center' }}><CircularProgress size={24} /></Box>}
                {vm.recordingError && <Alert severity="warning">Could not load the recording: {vm.recordingError}</Alert>}
                {vm.recordingUrl && (vm.mediaKind === 'video' ? (
                  <Box component="video" ref={vm.playerRef} src={vm.recordingUrl} controls
                       onTimeUpdate={vm.onTimeUpdate} onPlay={vm.onPlay} onPause={vm.onPause}
                       sx={{ width: '100%', borderRadius: 1, bgcolor: 'black' }} />
                ) : (
                  <Box component="audio" ref={vm.playerRef} src={vm.recordingUrl} controls
                       onTimeUpdate={vm.onTimeUpdate} onPlay={vm.onPlay} onPause={vm.onPause}
                       sx={{ width: '100%' }} />
                ))}
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
                  Click a timestamp to jump to that moment.
                </Typography>
              </CardContent></Card>
            )}

            <Card variant="outlined"><CardContent>
              <Typography variant="subtitle2">Speakers</Typography>
              <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 2 }}>
                Mark who is the researcher. Analysis focuses on participants.
              </Typography>
              <SpeakerPanel speakers={vm.speakers} disabled={vm.savingSpeakers}
                            error={vm.speakerError} onChange={vm.saveSpeaker} />
            </CardContent></Card>
          </Stack>

          {/* Right: the transcript */}
          <Card variant="outlined"><CardContent>
            {vm.totalSegments === 0 ? (
              <>
                <Typography variant="subtitle2" gutterBottom>Transcript</Typography>
                <Typography variant="body2" sx={{ whiteSpace: 'pre-wrap', lineHeight: 1.7 }}>
                  {t.content || 'This transcript is empty.'}
                </Typography>
              </>
            ) : (
              <>
                <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2} alignItems={{ sm: 'center' }} sx={{ mb: 2 }}>
                  <TextField size="small" placeholder="Search in transcript…" value={vm.search}
                             onChange={(e) => vm.setSearch(e.target.value)} sx={{ flex: 1 }}
                             InputProps={{ startAdornment: <InputAdornment position="start"><Search fontSize="small" /></InputAdornment> }} />
                  <FormControlLabel label="Participants only" sx={{ whiteSpace: 'nowrap' }}
                                    control={<Switch checked={vm.participantsOnly}
                                                     onChange={(e) => vm.setParticipantsOnly(e.target.checked)} />} />
                </Stack>
                <Box sx={{ mb: 1.5 }}><TranscriptVariantToggle variants={vm.variants} /></Box>
                {/* Toolbar row: clip actions. */}
                {vm.canClip && (
                  <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 1, minHeight: 36 }}>
                    {vm.selection ? (
                      <>
                        <Button size="small" variant="contained" startIcon={<ContentCut />} onClick={vm.openSaveClip}>
                          Save clip ({vm.selectedCount} turn{vm.selectedCount === 1 ? '' : 's'})
                        </Button>
                        <Button size="small" onClick={vm.clearSelection}>Clear</Button>
                      </>
                    ) : (
                      <Typography variant="caption" color="text.secondary">
                        Tick one or more consecutive turns (Shift-click for a range) to save them as a clip.
                      </Typography>
                    )}
                  </Stack>
                )}
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>
                  {vm.segments.length === vm.totalSegments
                    ? `${vm.totalSegments} turns`
                    : `${vm.segments.length} of ${vm.totalSegments} turns`}
                </Typography>
                <SegmentList segments={vm.segments} speakers={vm.shownBySpeaker} activeIdx={vm.activeIdx}
                             follow={vm.playing} canSeek={!!vm.recordingUrl} onSeek={vm.seek}
                             highlight={vm.search} focusIdx={vm.focusIdx}
                             selection={vm.canClip ? vm.selection : undefined}
                             onToggleTurn={vm.canClip ? vm.toggleTurn : undefined}
                             clipMarks={vm.clipMarks} />
              </>
            )}
          </CardContent></Card>
        </Box>
      )}
      <SaveClipDialog saver={vm.saver} />
    </AppShell>
  );
}

'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { Alert, Box, Button, CircularProgress, Stack, Typography } from '@mui/material';
import { PlayArrow, SkipNext } from '@mui/icons-material';
import { useQueryClient } from '@tanstack/react-query';
import { clipKeys, useClipBlob } from '@/store/queries/clips';
import { clipsRequests } from '@/store/requests/clips';
import { clipSpeakers } from '@/helpers/clips/format';
import type { Clip } from '@/types/clips';

/** Plays a reel's clips one after another in the browser (no render needed).
 *  Recorded clips play their own media; text-only quote clips show as a card for a few seconds. */
export function ReelPreview({ clips }: { clips: Clip[] }) {
  const qc = useQueryClient();
  const [started, setStarted] = useState(false);
  const [index, setIndex] = useState(0);
  const clip = clips[index];

  const next = () => {
    if (index + 1 < clips.length) { setIndex(index + 1); return; }
    setStarted(false);
    setIndex(0);
  };

  // Warm up the next recorded clip while the current one plays.
  useEffect(() => {
    if (!started) return;
    const upcoming = clips.slice(index + 1).find((c) => c.has_media);
    if (upcoming) {
      void qc.prefetchQuery({ queryKey: clipKeys.media(upcoming.id), queryFn: () => clipsRequests.mediaBlob(upcoming.id),
                              staleTime: Infinity });
    }
  }, [started, index, clips, qc]);

  if (clips.length === 0) return null;

  return (
    <Box sx={{ bgcolor: 'grey.900', color: 'common.white', borderRadius: 2, p: 2, minHeight: 220 }}>
      {!started ? (
        <Stack alignItems="center" justifyContent="center" spacing={1.5} sx={{ minHeight: 188 }}>
          <Button variant="contained" startIcon={<PlayArrow />} onClick={() => { setIndex(0); setStarted(true); }}>
            Preview reel
          </Button>
          <Typography variant="caption" sx={{ opacity: 0.7 }}>
            Plays {clips.length} clip{clips.length === 1 ? '' : 's'} in order. No render needed.
          </Typography>
        </Stack>
      ) : (
        <>
          <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ mb: 1 }}>
            <Typography variant="caption" sx={{ opacity: 0.8 }}>
              Clip {index + 1} of {clips.length}: {clipSpeakers(clip)} · {clip.transcript_title}
            </Typography>
            <Button size="small" color="inherit" startIcon={<SkipNext />} onClick={next}>Next</Button>
          </Stack>
          {clip.has_media
            ? <RecordedClip key={clip.id} clip={clip} onEnded={next} />
            : <QuoteCard key={clip.id} clip={clip} onDone={next} />}
        </>
      )}
    </Box>
  );
}

function RecordedClip({ clip, onEnded }: { clip: Clip; onEnded: () => void }) {
  const blob = useClipBlob(clip.id, true);
  const url = useMemo(() => (blob.data ? URL.createObjectURL(blob.data) : null), [blob.data]);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

  if (blob.error) {
    return <Alert severity="warning" action={<Button color="inherit" size="small" onClick={onEnded}>Skip</Button>}>
      Could not load “{clip.title}”.
    </Alert>;
  }
  if (!url) return <Stack alignItems="center" sx={{ py: 6 }}><CircularProgress size={28} color="inherit" /></Stack>;
  return clip.media_kind === 'video'
    ? <Box component="video" src={url} controls autoPlay onEnded={onEnded} sx={{ width: '100%', maxHeight: 360, bgcolor: 'black' }} />
    : (
      <Box>
        <Typography variant="body1" sx={{ fontStyle: 'italic', my: 2, whiteSpace: 'pre-wrap' }}>“{clip.quote_text}”</Typography>
        <Box component="audio" src={url} controls autoPlay onEnded={onEnded} sx={{ width: '100%' }} />
      </Box>
    );
}

function QuoteCard({ clip, onDone }: { clip: Clip; onDone: () => void }) {
  const done = useRef(onDone);
  done.current = onDone;
  useEffect(() => {
    const id = setTimeout(() => done.current(), Math.max(clip.duration_sec, 3) * 1000);
    return () => clearTimeout(id);
  }, [clip.id, clip.duration_sec]);
  return (
    <Stack justifyContent="center" sx={{ minHeight: 150 }}>
      <Typography variant="h6" sx={{ fontStyle: 'italic', whiteSpace: 'pre-wrap' }}>“{clip.quote_text}”</Typography>
    </Stack>
  );
}

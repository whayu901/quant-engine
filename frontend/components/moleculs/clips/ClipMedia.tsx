'use client';

import { useEffect, useMemo, useState } from 'react';
import { Alert, Box, Button, CircularProgress } from '@mui/material';
import { PlayArrow } from '@mui/icons-material';
import { useClipBlob } from '@/store/queries/clips';
import type { Clip } from '@/types/clips';

/** Inline player for one clip. The media is only fetched (and cut on the server) when the user presses play. */
export function ClipMedia({ clip }: { clip: Clip }) {
  const [wanted, setWanted] = useState(false);
  const blob = useClipBlob(clip.id, wanted && clip.has_media);
  const url = useMemo(() => (blob.data ? URL.createObjectURL(blob.data) : null), [blob.data]);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

  if (!clip.has_media) return null;
  if (!wanted) {
    return <Button size="small" startIcon={<PlayArrow />} onClick={() => setWanted(true)}>Play clip</Button>;
  }
  if (blob.error) return <Alert severity="warning">Could not load this clip: {(blob.error as Error).message}</Alert>;
  if (!url) return <Box sx={{ py: 1 }}><CircularProgress size={20} /></Box>;
  return clip.media_kind === 'video'
    ? <Box component="video" src={url} controls autoPlay sx={{ width: '100%', borderRadius: 1, bgcolor: 'black' }} />
    : <Box component="audio" src={url} controls autoPlay sx={{ width: '100%' }} />;
}

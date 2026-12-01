'use client';

import { useEffect, useRef } from 'react';
import { Box, ButtonBase, Stack, Typography } from '@mui/material';
import { formatTime } from '@/helpers/transcripts/format';
import type { Segment } from '@/types/transcripts';

interface SpeakerInfo { display: string; color: string; role: string }

interface Props {
  segments: Segment[];
  speakers: Map<string, SpeakerInfo>;
  activeIdx: number | null;
  /** Keep the active turn in view while the recording plays. */
  follow: boolean;
  canSeek: boolean;
  onSeek: (seg: Segment) => void;
  highlight?: string;
  /** A turn to scroll to and mark once (e.g. opened from an analysis quote). */
  focusIdx?: number | null;
}

function Highlighted({ text, q }: { text: string; q?: string }) {
  const term = q?.trim();
  if (!term) return <>{text}</>;
  const parts = text.split(new RegExp(`(${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'ig'));
  return <>{parts.map((p, i) => (p.toLowerCase() === term.toLowerCase()
    ? <Box key={i} component="mark" sx={{ bgcolor: 'warning.light', px: 0.25, borderRadius: 0.5 }}>{p}</Box>
    : p))}</>;
}

/** The transcript as speaker turns. Clicking a timestamp seeks the recording. */
export function SegmentList({ segments, speakers, activeIdx, follow, canSeek, onSeek, highlight, focusIdx }: Props) {
  const refs = useRef(new Map<number, HTMLDivElement>());
  const focused = useRef(false);

  useEffect(() => {
    if (!follow || activeIdx == null) return;
    refs.current.get(activeIdx)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [activeIdx, follow]);

  useEffect(() => {
    if (focused.current || focusIdx == null) return;
    const el = refs.current.get(focusIdx);
    if (el) {
      el.scrollIntoView({ block: 'center' });
      focused.current = true;
    }
  }, [focusIdx, segments]);

  if (segments.length === 0) {
    return <Typography variant="body2" color="text.secondary" sx={{ py: 4, textAlign: 'center' }}>
      No turns match.
    </Typography>;
  }

  return (
    <Stack spacing={0.5}>
      {segments.map((seg) => {
        const spk = speakers.get(seg.speaker ?? '');
        const active = seg.idx === activeIdx;
        const focus = seg.idx === focusIdx;
        const researcher = spk?.role === 'researcher';
        return (
          <Box key={seg.idx}
               ref={(el: HTMLDivElement | null) => { if (el) refs.current.set(seg.idx, el); else refs.current.delete(seg.idx); }}
               sx={{ display: 'grid', gridTemplateColumns: '56px 1fr', gap: 1.5, p: 1, borderRadius: 1.5,
                     bgcolor: active ? 'action.selected' : focus ? 'warning.light' : 'transparent',
                     outline: focus ? '2px solid' : 'none', outlineColor: 'warning.main',
                     transition: 'background-color .2s' }}>
            <ButtonBase disabled={!canSeek || seg.start_sec == null} onClick={() => onSeek(seg)}
                        sx={{ alignSelf: 'start', justifyContent: 'flex-start', borderRadius: 1, px: 0.5, py: 0.25,
                              color: canSeek ? 'primary.main' : 'text.disabled', fontVariantNumeric: 'tabular-nums',
                              fontSize: 12, '&:hover': { bgcolor: canSeek ? 'action.hover' : undefined } }}
                        aria-label={seg.start_sec != null ? `Play from ${formatTime(seg.start_sec)}` : undefined}>
              {formatTime(seg.start_sec) || '·'}
            </ButtonBase>
            <Box>
              <Typography variant="caption" sx={{ fontWeight: 700, color: spk?.color ?? 'text.secondary' }}>
                {spk?.display ?? seg.speaker ?? 'Unknown'}
              </Typography>
              <Typography variant="body2" sx={{ color: researcher ? 'text.secondary' : 'text.primary',
                                                 fontStyle: researcher ? 'italic' : 'normal', lineHeight: 1.6 }}>
                <Highlighted text={seg.text ?? ''} q={highlight} />
              </Typography>
            </Box>
          </Box>
        );
      })}
    </Stack>
  );
}

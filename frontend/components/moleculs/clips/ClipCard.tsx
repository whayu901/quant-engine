'use client';

import NextLink from 'next/link';
import {
  Box, Card, CardContent, Checkbox, Chip, IconButton, Link as MuiLink, Stack, Tooltip, Typography,
} from '@mui/material';
import { DeleteOutline, EditOutlined, OpenInNew } from '@mui/icons-material';
import { clipLength, clipSpeakers } from '@/helpers/clips/format';
import { formatTime } from '@/helpers/transcripts/format';
import type { Clip } from '@/types/clips';
import { ClipMedia } from './ClipMedia';

interface Props {
  clip: Clip;
  projectId: string;
  selected?: boolean;
  canEdit: boolean;
  onSelect?: (checked: boolean) => void;
  onEdit?: () => void;
  onDelete?: () => void;
  /** Hide the player and actions (used inside the reel list). */
  compact?: boolean;
}

/** One clip: quote, speaker, source interview, tags, and an inline player. */
export function ClipCard({ clip, projectId, selected, canEdit, onSelect, onEdit, onDelete, compact }: Props) {
  const href = `/projects/${projectId}/transcripts/${clip.transcript_id}${clip.start_idx != null ? `?turn=${clip.start_idx}` : ''}`;
  return (
    <Card variant="outlined" sx={{ borderColor: selected ? 'primary.main' : undefined }}>
      <CardContent sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
        {onSelect && (
          <Checkbox size="small" checked={!!selected} onChange={(e) => onSelect(e.target.checked)}
                    inputProps={{ 'aria-label': `Select clip ${clip.title}` }} sx={{ mt: -0.5, ml: -1 }} />
        )}
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Stack direction="row" alignItems="center" spacing={1}>
            <Typography variant="subtitle2" sx={{ fontWeight: 700, flex: 1 }} noWrap>{clip.title}</Typography>
            <Chip size="small" variant="outlined" label={clipLength(clip)} />
            {!compact && canEdit && onEdit && (
              <Tooltip title="Edit"><IconButton size="small" onClick={onEdit}><EditOutlined fontSize="small" /></IconButton></Tooltip>
            )}
            {!compact && canEdit && onDelete && (
              <Tooltip title="Delete clip"><IconButton size="small" onClick={onDelete}><DeleteOutline fontSize="small" /></IconButton></Tooltip>
            )}
          </Stack>
          <Box sx={{ borderLeft: 3, borderColor: 'primary.main', pl: 1.5, my: 1 }}>
            <Typography variant="body2" sx={{ fontStyle: 'italic', lineHeight: 1.6, whiteSpace: 'pre-wrap' }}>
              “{clip.quote_text}”
            </Typography>
          </Box>
          <Stack direction="row" spacing={1} alignItems="center" sx={{ flexWrap: 'wrap', rowGap: 0.5 }}>
            {clipSpeakers(clip) && <Typography variant="caption" sx={{ fontWeight: 700 }}>{clipSpeakers(clip)}</Typography>}
            <Typography variant="caption" color="text.secondary">
              {clip.transcript_title}{clip.has_media ? ` · ${formatTime(clip.start_sec)}` : ''}
            </Typography>
            <MuiLink component={NextLink} href={href} variant="caption"
                     sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.25 }}>
              Open interview <OpenInNew sx={{ fontSize: 12 }} />
            </MuiLink>
            {clip.tags.map((t) => <Chip key={t} size="small" label={t} />)}
          </Stack>
          {clip.note && <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{clip.note}</Typography>}
          {!compact && <Box sx={{ mt: 1 }}><ClipMedia clip={clip} /></Box>}
        </Box>
      </CardContent>
    </Card>
  );
}

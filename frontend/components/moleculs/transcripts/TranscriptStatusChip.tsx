'use client';

import { Chip, CircularProgress, Tooltip } from '@mui/material';
import { STATUS_LABEL, statusColor } from '@/helpers/transcripts/format';
import { isTranscribing, type Transcript } from '@/types/transcripts';

/** Transcription status, with a spinner while ASR runs and the error on hover. */
export function TranscriptStatusChip({ transcript }: { transcript: Transcript }) {
  const busy = isTranscribing(transcript);
  const chip = (
    <Chip
      size="small"
      label={STATUS_LABEL[transcript.transcription_status] ?? transcript.transcription_status}
      color={statusColor(transcript.transcription_status)}
      icon={busy ? <CircularProgress size={12} color="inherit" /> : undefined}
    />
  );
  return transcript.transcription_status === 'error' && transcript.transcription_error
    ? <Tooltip title={transcript.transcription_error}>{chip}</Tooltip>
    : chip;
}

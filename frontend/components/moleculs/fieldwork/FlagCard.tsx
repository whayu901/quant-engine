'use client';

import { Box, Button, Chip, Divider, Stack, Typography } from '@mui/material';
import { CheckCircle, DoNotDisturb } from '@mui/icons-material';
import { checkLabel, describeFlag } from '@/helpers/fieldwork/flagText';
import { severityColor } from '@/helpers/fieldwork/qcStatus';
import { formatWhen } from '@/helpers/fieldwork/auditText';
import type { QCFlag } from '@/types/fieldwork';

interface FlagCardProps {
  flag: QCFlag;
  /** external_id of the interview, so "shared with" lists can omit itself. */
  selfRef?: string | null;
  disabled?: boolean;
  onConfirm: () => void;
  onDismiss: () => void;
}

/** One QC flag: label, plain-language explanation, raw evidence, reviewer actions. */
export function FlagCard({ flag, selfRef, disabled, onConfirm, onDismiss }: FlagCardProps) {
  const sentence = describeFlag(flag.check, flag.detail as Record<string, unknown> | null, selfRef);
  return (
    <Box sx={{ p: 1.5, border: '1px solid', borderColor: 'divider', borderRadius: 2,
               opacity: flag.status === 'dismissed' ? 0.5 : 1 }}>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 0.5 }}>
        <Chip size="small" label={checkLabel(flag.check)} color={severityColor(flag.severity)} />
        <Typography variant="caption" color="text.secondary">{flag.severity}</Typography>
        {flag.status !== 'open' && (
          <Chip size="small" variant="outlined" label={flag.status} sx={{ textTransform: 'capitalize' }} />
        )}
      </Stack>
      {sentence && <Typography variant="body2" sx={{ mb: 0.5 }}>{sentence}</Typography>}
      {flag.status !== 'open' && (
        <Box sx={{ mb: 0.5, p: 1, borderRadius: 1, backgroundColor: 'action.hover' }}>
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
            {flag.status === 'confirmed' ? 'Confirmed' : 'Dismissed'} by {flag.reviewer_name ?? 'unknown reviewer'}
            {' · '}{flag.review_time_unknown ? 'time not recorded (reviewed before audit trail)' : formatWhen(flag.reviewed_at)}
          </Typography>
          {flag.reason && <Typography variant="body2">Reason: {flag.reason}</Typography>}
        </Box>
      )}
      <Box component="details" sx={{ '& summary': { cursor: 'pointer', fontSize: 11, color: 'text.secondary' } }}>
        <summary>Raw evidence</summary>
        <Box component="pre" sx={{ m: 0, mt: 0.5, fontSize: 11, whiteSpace: 'pre-wrap', wordBreak: 'break-word',
                                  color: 'text.secondary', maxHeight: 120, overflow: 'auto' }}>
          {JSON.stringify(flag.detail ?? {}, null, 2)}
        </Box>
      </Box>
      <Divider sx={{ my: 1 }} />
      <Stack direction="row" spacing={1}>
        <Button size="small" variant="outlined" color="success" startIcon={<CheckCircle />}
                disabled={disabled || flag.status === 'confirmed'} onClick={onConfirm}>Confirm</Button>
        <Button size="small" variant="outlined" color="warning" startIcon={<DoNotDisturb />}
                disabled={disabled || flag.status === 'dismissed'} onClick={onDismiss}>Dismiss</Button>
      </Stack>
    </Box>
  );
}

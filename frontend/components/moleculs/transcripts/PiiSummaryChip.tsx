'use client';

import { useState } from 'react';
import { Box, Chip, Popover, Stack, Typography } from '@mui/material';
import { ShieldOutlined } from '@mui/icons-material';
import type { PiiSummary } from '@/types/transcripts';

const LABEL: Record<string, string> = {
  NAMA: 'Names', TELEPON: 'Phone numbers', EMAIL: 'Emails', NIK: 'NIK', NPWP: 'NPWP', REKENING: 'Bank accounts',
  KARTU: 'Card numbers', ALAMAT: 'Addresses', PLAT: 'Plate numbers', TGL_LAHIR: 'Dates of birth',
  ISTILAH: 'Project terms',
};

/** "PII 7" chip; click for the count per type that masking replaces. */
export function PiiSummaryChip({ summary }: { summary?: PiiSummary | null }) {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  if (!summary) return null;
  return (
    <>
      <Chip size="small" variant="outlined" icon={<ShieldOutlined />} label={`PII ${summary.total}`}
            color={summary.total ? 'warning' : 'default'} onClick={(e) => setAnchor(e.currentTarget)} />
      <Popover open={!!anchor} anchorEl={anchor} onClose={() => setAnchor(null)}>
        <Box sx={{ p: 2, minWidth: 220 }}>
          <Typography variant="subtitle2" gutterBottom>Personal data found</Typography>
          {summary.total === 0 ? (
            <Typography variant="body2" color="text.secondary">Nothing detected.</Typography>
          ) : (
            <Stack spacing={0.5}>
              {Object.entries(summary.by_type).map(([type, n]) => (
                <Stack key={type} direction="row" justifyContent="space-between">
                  <Typography variant="body2">{LABEL[type] ?? type}</Typography>
                  <Typography variant="body2" fontWeight={600}>{n}</Typography>
                </Stack>
              ))}
            </Stack>
          )}
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.5 }}>
            Detection is automatic: review the masked view before sharing.
          </Typography>
        </Box>
      </Popover>
    </>
  );
}

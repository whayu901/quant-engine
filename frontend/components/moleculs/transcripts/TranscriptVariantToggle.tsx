'use client';

import {
  Alert, Button, CircularProgress, LinearProgress, Stack, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material';
import { Translate } from '@mui/icons-material';
import { AiModeChip } from '@/components/moleculs/ai/AiModeChip';
import { PiiSummaryChip } from '@/components/moleculs/transcripts/PiiSummaryChip';
import type {
  PiiSummary, TranscriptLanguage, TranscriptVariant, Translation,
} from '@/types/transcripts';

// Structural subset of useTranscriptVariants(): pass the hook result straight in.
interface Props {
  variants: {
    variant: TranscriptVariant;
    setVariant: (v: TranscriptVariant) => void;
    isLoading: boolean;
    error: string | null;
    requestTranslation: () => void;
    requesting: boolean;
    translationStatus: Translation | null;
    translating: boolean;
    targetLanguage: TranscriptLanguage;
    piiSummary: PiiSummary | null;
  };
}

const LANGUAGE_NAME: Record<TranscriptLanguage, string> = { en: 'English', id: 'Indonesian' };

/** Original | Masked | English/Indonesian switch with translate button, progress, errors and PII counts. */
export function TranscriptVariantToggle({ variants: v }: Props) {
  const name = LANGUAGE_NAME[v.targetLanguage];
  const ts = v.translationStatus;
  const ready = ts?.status === 'done';
  const pct = ts && ts.progress_total ? Math.round((ts.progress_done / ts.progress_total) * 100) : 0;

  return (
    <Stack spacing={1}>
      <Stack direction="row" spacing={1.5} alignItems="center" flexWrap="wrap" useFlexGap>
        <ToggleButtonGroup size="small" exclusive value={v.variant}
                           onChange={(_, next: TranscriptVariant | null) => next && v.setVariant(next)}>
          <ToggleButton value="original">Original</ToggleButton>
          <ToggleButton value="masked">Masked</ToggleButton>
          <ToggleButton value="translation" disabled={!ready && !v.translating}>{name}</ToggleButton>
        </ToggleButtonGroup>

        {v.isLoading && <CircularProgress size={16} />}
        <PiiSummaryChip summary={v.piiSummary} />

        {!v.translating && (
          <Button size="small" startIcon={<Translate />} onClick={v.requestTranslation} disabled={v.requesting}>
            {ready ? `Re-translate to ${name}` : `Translate to ${name}`}
          </Button>
        )}
        {ts?.mode && <AiModeChip mode={ts.mode} model={ts.model} />}
        {ts?.mode === 'gemini' && (
          <Typography variant="caption" color="text.secondary">AI · Gemini — dummy data only</Typography>
        )}
      </Stack>

      {v.translating && (
        <Stack spacing={0.5}>
          <LinearProgress variant={pct ? 'determinate' : 'indeterminate'} value={pct} />
          <Typography variant="caption" color="text.secondary">
            Translating to {name}{ts?.progress_total ? ` (${ts.progress_done}/${ts.progress_total} turns)` : ''}…
          </Typography>
        </Stack>
      )}
      {v.variant === 'translation' && ready && ts?.masked && (
        <Typography variant="caption" color="text.secondary">
          This translation was made from the PII-masked text, so names and contact details appear as placeholders.
        </Typography>
      )}
      {v.variant === 'masked' && (
        <Typography variant="caption" color="text.secondary">
          Personal data is replaced with placeholders such as [NAMA_1] and [TELEPON]; speakers are anonymised.
        </Typography>
      )}
      {v.error && <Alert severity="error" sx={{ py: 0 }}>{v.error}</Alert>}
    </Stack>
  );
}

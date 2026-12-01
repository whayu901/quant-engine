'use client';

import { Alert, Chip, Tooltip } from '@mui/material';
import { AutoAwesome, TextSnippet } from '@mui/icons-material';

export type AiMode = 'claude' | 'gemini' | 'extractive';

const PROVIDER = { claude: 'Claude', gemini: 'Gemini' } as const;

/** Which engine produced the answers: Claude, Gemini, or the offline extractive mode. */
export function AiModeChip({ mode, model }: { mode?: AiMode | null; model?: string | null }) {
  if (!mode) return null;
  if (mode === 'extractive') {
    return (
      <Tooltip title="No AI key configured: shows the participants' most relevant turns instead of an AI summary">
        <Chip size="small" variant="outlined" icon={<TextSnippet />} label="Extractive" />
      </Tooltip>
    );
  }
  return (
    <Tooltip title={model ? `Powered by ${model}` : `Powered by ${PROVIDER[mode]}`}>
      <Chip size="small" variant="outlined" color={mode === 'gemini' ? 'info' : 'default'}
            icon={<AutoAwesome />} label={`AI · ${PROVIDER[mode]}`} />
    </Tooltip>
  );
}

/** Gemini's free tier lets Google use prompts to improve its products: keep real client data out. */
export function GeminiDataWarning({ mode }: { mode?: AiMode | null }) {
  if (mode !== 'gemini') return null;
  return (
    <Alert severity="info" sx={{ mb: 3 }}>
      Running on Gemini (free tier) for testing. Google may use prompts to improve its products, so use dummy
      interviews only, not real client data.
    </Alert>
  );
}

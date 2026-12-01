// Server-state for the masked + translated variants of a transcript (PII masking, translation).

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { transcriptsRequests } from '@/store/requests/transcripts';
import { isTranslating, type TranscriptLanguage } from '@/types/transcripts';

const POLL_MS = 2500;

export const variantKeys = {
  masked: (id: string) => ['transcripts', 'masked', id] as const,
  translations: (id: string) => ['transcripts', 'translations', id] as const,
  translation: (id: string, lang: TranscriptLanguage) => ['transcripts', 'translation', id, lang] as const,
};

/** PII-masked segments + counts per type. Readable by every role. */
export function useMaskedTranscript(transcriptId: string) {
  return useQuery({
    queryKey: variantKeys.masked(transcriptId),
    queryFn: () => transcriptsRequests.masked(transcriptId),
    enabled: !!transcriptId,
    staleTime: 30_000,
  });
}

/** Status of each translation; polls while one is running. */
export function useTranslations(transcriptId: string) {
  return useQuery({
    queryKey: variantKeys.translations(transcriptId),
    queryFn: () => transcriptsRequests.translations(transcriptId),
    enabled: !!transcriptId,
    refetchInterval: (q) => (q.state.data?.some(isTranslating) ? POLL_MS : false),
  });
}

/** The translated turns (only fetched once the translation is done). */
export function useTranslation(transcriptId: string, language: TranscriptLanguage, enabled: boolean, updatedAt?: string | null) {
  return useQuery({
    queryKey: [...variantKeys.translation(transcriptId, language), updatedAt ?? null],
    queryFn: () => transcriptsRequests.translation(transcriptId, language),
    enabled: !!transcriptId && enabled,
    staleTime: Infinity,
  });
}

export function useRequestTranslation(transcriptId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (target: TranscriptLanguage) => transcriptsRequests.requestTranslation(transcriptId, target),
    onSuccess: () => qc.invalidateQueries({ queryKey: variantKeys.translations(transcriptId) }),
  });
}

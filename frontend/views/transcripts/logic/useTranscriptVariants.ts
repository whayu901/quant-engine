'use client';

import { useMemo, useState } from 'react';
import {
  useMaskedTranscript, useRequestTranslation, useTranslation, useTranslations,
} from '@/store/queries/transcriptVariants';
import {
  isTranslating, type TranscriptLanguage, type TranscriptVariant, type Translation,
} from '@/types/transcripts';

/** Translate into the other language: an Indonesian (or unknown) transcript -> English, English -> Indonesian. */
export const targetLanguageFor = (language?: string | null): TranscriptLanguage =>
  (language ?? '').toLowerCase().startsWith('en') ? 'id' : 'en';

/**
 * Original | Masked | Translation for one transcript. The viewer only swaps the text it renders:
 *
 *   const v = useTranscriptVariants(transcriptId, transcript?.language);
 *   text = v.textForIdx(seg.idx, seg.text ?? '');   // per turn
 *   name = v.speakerLabel(seg.speaker, display);    // masked variant shows "Participant 1"
 *
 * `masked` text is never faked: until it has loaded, turns render empty rather than falling back
 * to the original, so nothing leaks while switching.
 */
export function useTranscriptVariants(transcriptId: string, language?: string | null) {
  const target = targetLanguageFor(language);
  const [variant, setVariant] = useState<TranscriptVariant>('original');

  const masked = useMaskedTranscript(transcriptId);
  const translations = useTranslations(transcriptId);
  const requestMutation = useRequestTranslation(transcriptId);

  const translationStatus: Translation | null =
    translations.data?.find((t) => t.language === target) ?? null;
  const done = translationStatus?.status === 'done';
  const translated = useTranslation(transcriptId, target, done, translationStatus?.updated_at);

  const maskedByIdx = useMemo(
    () => new Map((masked.data?.segments ?? []).map((s) => [s.idx, s.text ?? ''])), [masked.data]);
  const translatedByIdx = useMemo(
    () => new Map((translated.data?.segments ?? []).map((s) => [s.idx, s.text])), [translated.data]);

  const textForIdx = (idx: number, originalText: string): string => {
    if (variant === 'masked') return maskedByIdx.get(idx) ?? '';
    if (variant === 'translation') return translatedByIdx.get(idx) ?? originalText;
    return originalText;
  };

  const speakerLabel = (speaker: string | null | undefined, fallback: string): string =>
    variant === 'masked' ? masked.data?.speaker_labels[speaker ?? 'Unknown'] ?? 'Participant' : fallback;

  const requestTranslation = () =>
    requestMutation.mutate(target, { onSuccess: () => setVariant('translation') });

  const error = (requestMutation.error as Error | null)?.message
    ?? (translationStatus?.status === 'error' ? translationStatus.error ?? 'Translation failed' : null)
    ?? (masked.error as Error | null)?.message ?? null;

  return {
    variant, setVariant,
    textForIdx, speakerLabel,
    isLoading: (variant === 'masked' && masked.isLoading) || (variant === 'translation' && done && translated.isLoading),
    error,
    requestTranslation,
    requesting: requestMutation.isPending,
    translationStatus,                       // null until a translation was ever requested
    translating: isTranslating(translationStatus),
    targetLanguage: target,
    piiSummary: masked.data?.summary ?? null,
  };
}

export type TranscriptVariantsState = ReturnType<typeof useTranscriptVariants>;

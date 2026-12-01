'use client';

import { useEffect, useState } from 'react';
import {
  useImportInterview, useIntegrations, useMeetingRecordings,
} from '@/store/queries/integrations';
import type {
  ImportSource, IntegrationProvider, MeetingRecording,
} from '@/types/integrations';

/** State for "Import from Google Meet / Zoom": pick provider -> recording -> source -> import. */
export function useImportFromMeeting(projectId: string, method: string, language: string, onDone: () => void) {
  const status = useIntegrations();
  const [provider, setProvider] = useState<IntegrationProvider>('google');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [source, setSource] = useState<ImportSource>('recording');

  const current = status.data?.find((s) => s.provider === provider);
  const ready = !!current?.configured && !!current?.connected;
  const recordings = useMeetingRecordings(ready ? provider : null);
  const importer = useImportInterview(projectId);

  const selected: MeetingRecording | undefined = recordings.data?.find((r) => r.id === selectedId);

  // Keep the chosen source valid for the selected recording.
  useEffect(() => {
    if (!selected) return;
    if (source === 'recording' && !selected.has_recording && selected.has_transcript) setSource('transcript');
    if (source === 'transcript' && !selected.has_transcript && selected.has_recording) setSource('recording');
  }, [selected, source]);

  const canImport = !!selected && !importer.isPending
    && (source === 'recording' ? selected.has_recording : selected.has_transcript);

  return {
    loading: status.isLoading,
    provider,
    setProvider: (p: IntegrationProvider) => { setProvider(p); setSelectedId(null); importer.reset(); },
    configured: !!current?.configured,
    connected: !!current?.connected,
    account: current?.account ?? null,
    recordings: recordings.data ?? [],
    recordingsLoading: recordings.isLoading,
    recordingsError: (recordings.error as Error | null)?.message ?? null,
    refetch: () => recordings.refetch(),
    selectedId,
    select: (id: string) => { setSelectedId(id); importer.reset(); },
    selected,
    source,
    setSource,
    canImport,
    busy: importer.isPending,
    error: (importer.error as Error | null)?.message ?? null,
    submit: () => selected && importer.mutate(
      { provider, recording_id: selected.id, source, language: language || undefined, method },
      { onSuccess: onDone }),
  };
}

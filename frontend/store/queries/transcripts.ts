// Server-state for the Transcripts domain.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { transcriptsRequests } from '@/store/requests/transcripts';
import {
  isTranscribing, type InterviewMethod, type SpeakerRolesPayload,
} from '@/types/transcripts';

const POLL_MS = 3000;

export const transcriptKeys = {
  all: ['transcripts'] as const,
  list: (projectId: string) => [...transcriptKeys.all, 'list', projectId] as const,
  detail: (id: string) => [...transcriptKeys.all, 'detail', id] as const,
  recording: (id: string) => [...transcriptKeys.all, 'recording', id] as const,
};

/** Polls every few seconds while any transcript in the project is still transcribing. */
export function useTranscripts(projectId: string) {
  return useQuery({
    queryKey: transcriptKeys.list(projectId),
    queryFn: () => transcriptsRequests.list(projectId),
    enabled: !!projectId,
    refetchInterval: (q) => (q.state.data?.some(isTranscribing) ? POLL_MS : false),
  });
}

export function useTranscript(transcriptId: string) {
  return useQuery({
    queryKey: transcriptKeys.detail(transcriptId),
    queryFn: () => transcriptsRequests.get(transcriptId),
    enabled: !!transcriptId,
    refetchInterval: (q) => (q.state.data && isTranscribing(q.state.data) ? POLL_MS : false),
  });
}

/** Object URL for the recording; revoked by the caller's effect on unmount. */
export function useRecordingBlob(transcriptId: string, enabled: boolean) {
  return useQuery({
    queryKey: transcriptKeys.recording(transcriptId),
    queryFn: () => transcriptsRequests.recordingBlob(transcriptId),
    enabled: !!transcriptId && enabled,
    staleTime: Infinity,
    gcTime: 0,
  });
}

export function useAddInterview(projectId: string) {
  const qc = useQueryClient();
  const done = () => qc.invalidateQueries({ queryKey: transcriptKeys.list(projectId) });
  return {
    uploadRecording: useMutation({
      mutationFn: (v: { file: File; method: InterviewMethod; language: string }) =>
        transcriptsRequests.uploadRecording(projectId, v.file, v.method, v.language),
      onSuccess: done,
    }),
    uploadText: useMutation({
      mutationFn: (v: { file: File; method: InterviewMethod }) =>
        transcriptsRequests.uploadText(projectId, v.file, v.method),
      onSuccess: done,
    }),
    paste: useMutation({
      mutationFn: (v: { title: string; method: InterviewMethod; content: string }) =>
        transcriptsRequests.paste(projectId, v),
      onSuccess: done,
    }),
  };
}

export function useSetSpeakerRoles(transcriptId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: SpeakerRolesPayload) => transcriptsRequests.setSpeakerRoles(transcriptId, body),
    onSuccess: (detail) => qc.setQueryData(transcriptKeys.detail(transcriptId), detail),
  });
}

export function useRetryTranscription(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: transcriptsRequests.retry,
    onSuccess: () => qc.invalidateQueries({ queryKey: transcriptKeys.list(projectId) }),
  });
}

export function useDeleteTranscript(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: transcriptsRequests.remove,
    onSuccess: () => qc.invalidateQueries({ queryKey: transcriptKeys.list(projectId) }),
  });
}

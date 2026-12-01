// Transcripts requests — plain HTTP calls (backend app/modules/transcripts/router.py).

import { apiClient } from '@/lib/api-client';
import type {
  InterviewMethod, MaskedTranscript, SpeakerRolesPayload, Transcript, TranscriptDetail, TranscriptLanguage,
  Translation, TranslationDetail,
} from '@/types/transcripts';

const multipart = { headers: { 'Content-Type': 'multipart/form-data' } };

function fileForm(file: File) {
  const form = new FormData();
  form.append('file', file);
  return form;
}

export const transcriptsRequests = {
  list(projectId: string) {
    return apiClient.get<Transcript[]>(`/projects/${projectId}/transcripts`);
  },

  get(transcriptId: string) {
    return apiClient.get<TranscriptDetail>(`/transcripts/${transcriptId}`);
  },

  /** Audio/video recording -> background transcription (ASR + diarization). */
  uploadRecording(projectId: string, file: File, method: InterviewMethod, language: string) {
    return apiClient.post<Transcript>(`/projects/${projectId}/media`, fileForm(file),
      { ...multipart, params: { method, language } });
  },

  /** .txt / .docx transcript. */
  uploadText(projectId: string, file: File, method: InterviewMethod) {
    return apiClient.post<Transcript>(`/projects/${projectId}/transcripts/upload`, fileForm(file),
      { ...multipart, params: { method } });
  },

  paste(projectId: string, body: { title: string; method: InterviewMethod; content: string }) {
    return apiClient.post<Transcript>(`/projects/${projectId}/transcripts`, body);
  },

  setSpeakerRoles(transcriptId: string, body: SpeakerRolesPayload) {
    return apiClient.patch<TranscriptDetail>(`/transcripts/${transcriptId}/speakers`, body);
  },

  retry(transcriptId: string) {
    return apiClient.post<Transcript>(`/transcripts/${transcriptId}/retry`);
  },

  remove(transcriptId: string) {
    return apiClient.delete<{ deleted: string }>(`/transcripts/${transcriptId}`);
  },

  /** The recording needs the bearer token, so it is fetched as a Blob
   *  (an <audio src> can't send auth headers) and played from an object URL. */
  recordingBlob(transcriptId: string) {
    return apiClient.get<Blob>(`/transcripts/${transcriptId}/media`, { responseType: 'blob' });
  },

  /** Segments with PII replaced by placeholders + counts per type (any role). */
  masked(transcriptId: string) {
    return apiClient.get<MaskedTranscript>(`/transcripts/${transcriptId}/masked`);
  },

  translations(transcriptId: string) {
    return apiClient.get<Translation[]>(`/transcripts/${transcriptId}/translations`);
  },

  translation(transcriptId: string, language: TranscriptLanguage) {
    return apiClient.get<TranslationDetail>(`/transcripts/${transcriptId}/translations/${language}`);
  },

  /** Queue a translation job (400 when no AI provider is configured). */
  requestTranslation(transcriptId: string, target: TranscriptLanguage) {
    return apiClient.post<Translation>(`/transcripts/${transcriptId}/translations`, { target });
  },
};

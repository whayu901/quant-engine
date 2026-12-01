'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { useProject } from '@/store/queries/projects';
import { useRecordingBlob, useSetSpeakerRoles, useTranscript } from '@/store/queries/transcripts';
import { speakerColor } from '@/helpers/transcripts/format';
import { isTranscribing, type Segment, type Speaker, type SpeakerRole } from '@/types/transcripts';

export interface SpeakerView extends Speaker {
  display: string;   // label if set, else the raw speaker name
  color: string;
}

/** All state + handlers for the transcript viewer: playback sync, speakers, filters. */
export function useTranscriptView() {
  const router = useRouter();
  const params = useParams();
  const projectId = String(params.projectId);
  const transcriptId = String(params.transcriptId);
  // ?turn=<idx> — opened from a quote in an analysis: scroll to and highlight that turn.
  const turnParam = useSearchParams().get('turn');
  const focusIdx = turnParam != null && /^\d+$/.test(turnParam) ? Number(turnParam) : null;

  const project = useProject(projectId);
  const transcript = useTranscript(transcriptId);
  const setRoles = useSetSpeakerRoles(transcriptId);
  const t = transcript.data;

  // --- recording (fetched with auth as a Blob) -------------------------------
  const hasMedia = !!t?.media && !!t && !isTranscribing(t);
  const recording = useRecordingBlob(transcriptId, hasMedia);
  const recordingUrl = useMemo(
    () => (recording.data ? URL.createObjectURL(recording.data) : null), [recording.data]);
  useEffect(() => () => { if (recordingUrl) URL.revokeObjectURL(recordingUrl); }, [recordingUrl]);

  const playerRef = useRef<HTMLMediaElement | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [playing, setPlaying] = useState(false);

  // --- speakers --------------------------------------------------------------
  const speakers: SpeakerView[] = useMemo(() => {
    let p = 0;
    return (t?.speakers ?? []).map((s) => ({
      ...s,
      display: s.label || s.speaker,
      color: speakerColor(s.role, s.role === 'participant' ? p++ : 0),
    }));
  }, [t?.speakers]);
  const bySpeaker = useMemo(() => new Map(speakers.map((s) => [s.speaker, s])), [speakers]);

  const saveSpeaker = (speaker: string, role: SpeakerRole, label?: string | null) =>
    setRoles.mutate({ roles: { [speaker]: { role, label: label ?? bySpeaker.get(speaker)?.label ?? null } } });

  // --- segments: filters + active segment ------------------------------------
  const [search, setSearch] = useState('');
  const [participantsOnly, setParticipantsOnly] = useState(false);

  const segments = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (t?.segments ?? []).filter((seg) => {
      if (participantsOnly && bySpeaker.get(seg.speaker ?? '')?.role === 'researcher') return false;
      return !q || (seg.text ?? '').toLowerCase().includes(q)
        || (bySpeaker.get(seg.speaker ?? '')?.display ?? '').toLowerCase().includes(q);
    });
  }, [t?.segments, search, participantsOnly, bySpeaker]);

  const activeIdx = useMemo(() => {
    const seg = (t?.segments ?? []).find((s) =>
      s.start_sec != null && currentTime >= s.start_sec
      && (s.end_sec == null ? true : currentTime < s.end_sec));
    return seg?.idx ?? null;
  }, [t?.segments, currentTime]);

  const seek = (seg: Segment) => {
    const el = playerRef.current;
    if (!el || seg.start_sec == null) return;
    el.currentTime = seg.start_sec;
    void el.play();
  };

  return {
    projectId,
    projectName: project.data?.name ?? 'Project',
    transcript: t,
    isLoading: transcript.isLoading,
    error: transcript.error as Error | null,
    transcribing: !!t && isTranscribing(t),
    // recording
    hasMedia,
    mediaKind: t?.media?.kind ?? 'audio',
    recordingUrl,
    recordingLoading: recording.isLoading,
    recordingError: (recording.error as Error | null)?.message ?? null,
    playerRef,
    playing,
    onTimeUpdate: (e: React.SyntheticEvent<HTMLMediaElement>) => setCurrentTime(e.currentTarget.currentTime),
    onPlay: () => setPlaying(true),
    onPause: () => setPlaying(false),
    seek,
    activeIdx,
    focusIdx,
    // speakers
    speakers,
    bySpeaker,
    saveSpeaker,
    savingSpeakers: setRoles.isPending,
    speakerError: (setRoles.error as Error | null)?.message ?? null,
    // segments
    segments,
    totalSegments: t?.segments.length ?? 0,
    search, setSearch,
    participantsOnly, setParticipantsOnly,
    // nav
    goToProjects: () => router.push('/projects'),
    goToProject: () => router.push(`/projects/${projectId}`),
  };
}

'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { useTranscriptVariants } from './useTranscriptVariants';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { useProject } from '@/store/queries/projects';
import { useRecordingBlob, useSetSpeakerRoles, useTranscript } from '@/store/queries/transcripts';
import { useTranscriptClips } from '@/store/queries/clips';
import { useCanEdit } from '@/views/clips/logic/useCanEdit';
import { useSaveClip } from '@/views/clips/logic/useSaveClip';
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

  // Original | Masked (UU PDP) | Translation: only the rendered text and speaker labels change; idx stays.
  const variants = useTranscriptVariants(transcriptId, t?.language);
  const shownBySpeaker = useMemo(
    () => new Map(speakers.map((s) => [s.speaker, { ...s, display: variants.speakerLabel(s.speaker, s.display) }])),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [speakers, variants.variant, variants.piiSummary]);
  const segments = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (t?.segments ?? [])
      .map((seg) => ({ ...seg, text: variants.textForIdx(seg.idx, seg.text ?? '') }))
      .filter((seg) => {
        if (participantsOnly && bySpeaker.get(seg.speaker ?? '')?.role === 'researcher') return false;
        // search the text as shown, so the masked view never matches hidden names
        return !q || (seg.text ?? '').toLowerCase().includes(q)
          || (shownBySpeaker.get(seg.speaker ?? '')?.display ?? '').toLowerCase().includes(q);
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [t?.segments, search, participantsOnly, bySpeaker, shownBySpeaker, variants.variant, variants.isLoading,
      variants.translationStatus?.status]);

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

  // --- clips: select consecutive turns -> save as a clip -----------------------
  const canClip = useCanEdit();
  const clips = useTranscriptClips(projectId, transcriptId);
  const [selection, setSelection] = useState<{ lo: number; hi: number } | null>(null);
  const anchor = useRef<number | null>(null);
  const saver = useSaveClip(projectId, () => { setSelection(null); anchor.current = null; });

  const clipMarks = useMemo(() => {
    const marks = new Map<number, string[]>();
    for (const c of clips.data ?? []) {
      if (c.start_idx == null || c.end_idx == null) continue;
      for (let i = c.start_idx; i <= c.end_idx; i++) marks.set(i, [...(marks.get(i) ?? []), c.title]);
    }
    return marks;
  }, [clips.data]);

  /** Click toggles/extends a consecutive range; Shift-click selects from the last clicked turn. */
  const toggleTurn = (idx: number, shift: boolean) => {
    setSelection((cur) => {
      if (shift && anchor.current != null) {
        return { lo: Math.min(anchor.current, idx), hi: Math.max(anchor.current, idx) };
      }
      anchor.current = idx;
      if (!cur) return { lo: idx, hi: idx };
      if (idx >= cur.lo && idx <= cur.hi) {
        if (cur.lo === cur.hi) return null;                    // un-tick the only turn
        if (idx === cur.lo) return { lo: cur.lo + 1, hi: cur.hi };
        if (idx === cur.hi) return { lo: cur.lo, hi: cur.hi - 1 };
        return { lo: idx, hi: idx };                           // middle of the range: start over here
      }
      if (idx === cur.lo - 1) return { lo: idx, hi: cur.hi };
      if (idx === cur.hi + 1) return { lo: cur.lo, hi: idx };
      return { lo: idx, hi: idx };                             // not adjacent: new selection
    });
  };

  const openSaveClip = () => {
    if (!selection || !t) return;
    const turns = t.segments.filter((s) => s.idx >= selection.lo && s.idx <= selection.hi);
    const names = Array.from(new Set(turns.map((s) => bySpeaker.get(s.speaker ?? '')?.display ?? s.speaker ?? 'Unknown')));
    saver.open({
      transcriptId, startIdx: selection.lo, endIdx: selection.hi,
      quote: turns.map((s) => s.text ?? '').join('\n'),
      who: `${names.join(', ')} · ${t.title}`,
    });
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
    shownBySpeaker,
    variants,
    totalSegments: t?.segments.length ?? 0,
    search, setSearch,
    participantsOnly, setParticipantsOnly,
    // clips
    canClip,
    selection,
    selectedCount: selection ? selection.hi - selection.lo + 1 : 0,
    toggleTurn,
    clearSelection: () => { setSelection(null); anchor.current = null; },
    clipMarks,
    saver,
    openSaveClip,
    // nav
    goToProjects: () => router.push('/projects'),
    goToProject: () => router.push(`/projects/${projectId}`),
  };
}

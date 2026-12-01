// Server-state for the Clips & Reels domain.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { clipsRequests } from '@/store/requests/clips';
import type { ClipCreatePayload, ClipUpdatePayload, ReelUpdatePayload } from '@/types/clips';

const POLL_MS = 2000;

export const clipKeys = {
  all: ['clips'] as const,
  list: (projectId: string) => [...clipKeys.all, 'list', projectId] as const,
  forTranscript: (projectId: string, transcriptId: string) =>
    [...clipKeys.list(projectId), 'transcript', transcriptId] as const,
  media: (clipId: string) => [...clipKeys.all, 'media', clipId] as const,
  reels: (projectId: string) => [...clipKeys.all, 'reels', projectId] as const,
  reel: (reelId: string) => [...clipKeys.all, 'reel', reelId] as const,
};

export function useClips(projectId: string) {
  return useQuery({
    queryKey: clipKeys.list(projectId),
    queryFn: () => clipsRequests.list(projectId),
    enabled: !!projectId,
  });
}

/** Clips cut from one interview (drives the clip markers in the transcript viewer). */
export function useTranscriptClips(projectId: string, transcriptId: string) {
  return useQuery({
    queryKey: clipKeys.forTranscript(projectId, transcriptId),
    queryFn: () => clipsRequests.list(projectId, { transcript_id: transcriptId }),
    enabled: !!projectId && !!transcriptId,
  });
}

/** Saves a clip from a transcript; refreshes every clip list of the project. */
export function useCreateClip(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { transcriptId: string; body: ClipCreatePayload }) =>
      clipsRequests.create(v.transcriptId, v.body),
    onSuccess: () => qc.invalidateQueries({ queryKey: clipKeys.list(projectId) }),
  });
}

export function useUpdateClip(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { clipId: string; body: ClipUpdatePayload }) => clipsRequests.update(v.clipId, v.body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: clipKeys.list(projectId) });
      qc.invalidateQueries({ queryKey: clipKeys.all });
    },
  });
}

export function useDeleteClip(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: clipsRequests.remove,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: clipKeys.list(projectId) });
      qc.invalidateQueries({ queryKey: clipKeys.reels(projectId) });
    },
  });
}

/** The clip's audio/video as a Blob. Fetched only when the user presses play. */
export function useClipBlob(clipId: string, enabled: boolean) {
  return useQuery({
    queryKey: clipKeys.media(clipId),
    queryFn: () => clipsRequests.mediaBlob(clipId),
    enabled: !!clipId && enabled,
    staleTime: Infinity,
    gcTime: 5 * 60 * 1000,
  });
}

export function useReels(projectId: string) {
  return useQuery({
    queryKey: clipKeys.reels(projectId),
    queryFn: () => clipsRequests.listReels(projectId),
    enabled: !!projectId,
  });
}

/** Polls while the reel is being rendered. */
export function useReel(reelId: string) {
  return useQuery({
    queryKey: clipKeys.reel(reelId),
    queryFn: () => clipsRequests.getReel(reelId),
    enabled: !!reelId,
    refetchInterval: (q) => (q.state.data?.status === 'processing' ? POLL_MS : false),
  });
}

export function useReelActions(projectId: string, reelId?: string) {
  const qc = useQueryClient();
  const refreshLists = () => qc.invalidateQueries({ queryKey: clipKeys.reels(projectId) });
  return {
    create: useMutation({
      mutationFn: (v: { title: string; clip_ids: string[] }) => clipsRequests.createReel(projectId, v),
      onSuccess: refreshLists,
    }),
    update: useMutation({
      mutationFn: (body: ReelUpdatePayload) => clipsRequests.updateReel(reelId!, body),
      onSuccess: (reel) => { qc.setQueryData(clipKeys.reel(reel.id), reel); refreshLists(); },
    }),
    render: useMutation({
      mutationFn: (maskPii: boolean = false) => clipsRequests.render(reelId!, maskPii),
      onSuccess: (reel) => { qc.setQueryData(clipKeys.reel(reel.id), reel); refreshLists(); },
    }),
    remove: useMutation({
      mutationFn: clipsRequests.removeReel,
      onSuccess: refreshLists,
    }),
  };
}

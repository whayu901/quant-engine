'use client';

import { useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useClips, useDeleteClip, useReelActions, useReels, useUpdateClip } from '@/store/queries/clips';
import { useCanEdit } from './useCanEdit';
import type { Clip } from '@/types/clips';

/** Project -> Clips tab: filter, select, edit, delete, and turn a selection into a highlight reel. */
export function useClipsTab(projectId: string) {
  const router = useRouter();
  const canEdit = useCanEdit();
  const clips = useClips(projectId);
  const reels = useReels(projectId);
  const update = useUpdateClip(projectId);
  const remove = useDeleteClip(projectId);
  const reelActions = useReelActions(projectId);

  const [tag, setTag] = useState<string | null>(null);
  const [interview, setInterview] = useState<string>('');
  const [selected, setSelected] = useState<string[]>([]);   // click order = reel order
  const [editing, setEditing] = useState<Clip | null>(null);
  const [deleting, setDeleting] = useState<Clip | null>(null);
  const [reelOpen, setReelOpen] = useState(false);

  const all = clips.data ?? [];
  const tags = useMemo(() => Array.from(new Set(all.flatMap((c) => c.tags))).sort(), [all]);
  const interviews = useMemo(
    () => Array.from(new Map(all.map((c) => [c.transcript_id, c.transcript_title])).entries()), [all]);
  const visible = all.filter((c) => (!tag || c.tags.includes(tag)) && (!interview || c.transcript_id === interview));

  const toggle = (id: string, on: boolean) =>
    setSelected((s) => (on ? (s.includes(id) ? s : [...s, id]) : s.filter((x) => x !== id)));

  return {
    canEdit,
    clips: visible,
    totalClips: all.length,
    loading: clips.isLoading,
    error: clips.error as Error | null,
    tags, tag, setTag,
    interviews, interview, setInterview,
    // selection
    selected, isSelected: (id: string) => selected.includes(id), toggle,
    selectAllVisible: () => setSelected(visible.map((c) => c.id)),
    clearSelection: () => setSelected([]),
    // edit / delete
    editing,
    edit: setEditing,
    saveEdit: (v: { title: string; note: string; tags: string[] }) =>
      editing && update.mutate({ clipId: editing.id, body: v }, { onSuccess: () => setEditing(null) }),
    savingEdit: update.isPending,
    editError: (update.error as Error | null)?.message ?? null,
    deleting,
    askDelete: setDeleting,
    cancelDelete: () => { setDeleting(null); remove.reset(); },
    confirmDelete: () => deleting && remove.mutate(deleting.id, {
      onSuccess: () => { setSelected((s) => s.filter((x) => x !== deleting.id)); setDeleting(null); } }),
    deletingBusy: remove.isPending,
    deleteError: (remove.error as Error | null)?.message ?? null,
    // reels
    reels: reels.data ?? [],
    openReel: (id: string) => router.push(`/projects/${projectId}/reels/${id}`),
    reelDialog: {
      open: reelOpen,
      openDialog: () => { reelActions.create.reset(); setReelOpen(true); },
      close: () => setReelOpen(false),
      submit: (title: string) => reelActions.create.mutate(
        { title, clip_ids: selected },
        { onSuccess: (r) => { setReelOpen(false); setSelected([]); router.push(`/projects/${projectId}/reels/${r.id}`); } }),
      busy: reelActions.create.isPending,
      error: (reelActions.create.error as Error | null)?.message ?? null,
    },
  };
}

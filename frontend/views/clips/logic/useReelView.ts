'use client';

import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useProject } from '@/store/queries/projects';
import { useClips, useReel, useReelActions } from '@/store/queries/clips';
import { clipsRequests } from '@/store/requests/clips';
import { saveBlob } from '@/helpers/clips/format';
import { useCanEdit } from './useCanEdit';

/** One highlight reel: order, membership, title, in-browser preview, render + download. */
export function useReelView() {
  const router = useRouter();
  const params = useParams();
  const projectId = String(params.projectId);
  const reelId = String(params.reelId);
  const canEdit = useCanEdit();

  const project = useProject(projectId);
  const reel = useReel(reelId);
  const projectClips = useClips(projectId);
  const actions = useReelActions(projectId, reelId);
  const r = reel.data;

  const items = r?.items ?? [];
  const ids = items.map((i) => i.clip.id);
  const clips = items.map((i) => i.clip);
  const rendering = r?.status === 'processing';
  const locked = !canEdit || rendering || actions.update.isPending;

  const [title, setTitle] = useState('');
  useEffect(() => { if (r) setTitle(r.title); }, [r?.title]); // eslint-disable-line react-hooks/exhaustive-deps

  // Mask personal data in cards + captions (UU PDP); starts from the last render's choice.
  const [maskPii, setMaskPii] = useState(false);
  useEffect(() => { if (r) setMaskPii(!!r.mask_pii); }, [r?.mask_pii]); // eslint-disable-line react-hooks/exhaustive-deps

  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const setOrder = (next: string[]) => actions.update.mutate({ clip_ids: next });

  return {
    projectId,
    projectName: project.data?.name ?? 'Project',
    reel: r,
    clips,
    isLoading: reel.isLoading,
    error: reel.error as Error | null,
    canEdit,
    locked,
    // title
    title, setTitle,
    saveTitle: () => { if (r && title.trim() && title.trim() !== r.title) actions.update.mutate({ title: title.trim() }); },
    // order + membership
    moveUp: (i: number) => { if (i > 0) { const n = [...ids]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; setOrder(n); } },
    moveDown: (i: number) => { if (i < ids.length - 1) { const n = [...ids]; [n[i + 1], n[i]] = [n[i], n[i + 1]]; setOrder(n); } },
    removeAt: (i: number) => setOrder(ids.filter((_, k) => k !== i)),
    addClip: (clipId: string) => setOrder([...ids, clipId]),
    addable: (projectClips.data ?? []).filter((c) => !ids.includes(c.id)),
    updateError: (actions.update.error as Error | null)?.message ?? null,
    // render + download
    rendering,
    maskPii, setMaskPii,
    render: () => actions.render.mutate(maskPii),
    renderBusy: actions.render.isPending,
    renderError: (actions.render.error as Error | null)?.message ?? null,
    download: async () => {
      if (!r) return;
      setDownloading(true); setDownloadError(null);
      try {
        const blob = await clipsRequests.downloadBlob(r.id);
        saveBlob(blob, `${r.title.replace(/[^\w\- ]+/g, '').trim().replace(/\s+/g, '_') || 'reel'}${r.mask_pii ? '-masked' : ''}.mp4`);
      } catch (e) {
        setDownloadError((e as Error).message);
      } finally {
        setDownloading(false);
      }
    },
    downloading, downloadError,
    // delete
    confirmDelete,
    askDelete: () => setConfirmDelete(true),
    cancelDelete: () => setConfirmDelete(false),
    deleteReel: () => actions.remove.mutate(reelId, {
      onSuccess: () => router.push(`/projects/${projectId}?tab=clips`) }),
    deleting: actions.remove.isPending,
    // nav
    goToProjects: () => router.push('/projects'),
    goToProject: () => router.push(`/projects/${projectId}?tab=clips`),
  };
}

'use client';

import { useState } from 'react';
import { useCreateClip } from '@/store/queries/clips';

/** What the user is about to save: a turn range of one transcript, with a preview of the quote. */
export interface ClipTarget {
  transcriptId: string;
  startIdx: number;
  endIdx: number;
  quote: string;
  who: string;      // speakers + interview, shown above the quote
}

export interface ClipFormValues { title: string; note: string; tags: string[] }

/** "Save clip" flow shared by the transcript viewer and the evidence drawer. */
export function useSaveClip(projectId: string, onSaved?: () => void) {
  const create = useCreateClip(projectId);
  const [target, setTarget] = useState<ClipTarget | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  return {
    target,
    open: (t: ClipTarget) => { create.reset(); setTarget(t); },
    close: () => setTarget(null),
    submit: (v: ClipFormValues) => {
      if (!target) return;
      create.mutate(
        { transcriptId: target.transcriptId,
          body: { start_idx: target.startIdx, end_idx: target.endIdx,
                  title: v.title.trim() || undefined, note: v.note.trim() || undefined, tags: v.tags } },
        { onSuccess: () => { setTarget(null); setToast('Clip saved. Find it in the project’s Clips tab.'); onSaved?.(); } },
      );
    },
    busy: create.isPending,
    error: (create.error as Error | null)?.message ?? null,
    toast,
    closeToast: () => setToast(null),
  };
}

export type SaveClip = ReturnType<typeof useSaveClip>;

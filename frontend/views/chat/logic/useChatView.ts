'use client';

import { useEffect, useRef, useState } from 'react';
import { useParams, useRouter, useSearchParams } from 'next/navigation';
import { useProject } from '@/store/queries/projects';
import { useChat, useChatActions, useChats } from '@/store/queries/chat';
import type { Evidence } from '@/components/moleculs/analysis/EvidenceDrawer';
import type { Citation } from '@/types/analysis';

export const STARTER_QUESTIONS = [
  'Apa tema utama yang muncul dari semua interview?',
  'Bagaimana persepsi responden soal harga?',
  'Di mana pendapat responden paling berbeda satu sama lain?',
];

/** All state + handlers for the project chat: sessions, the conversation, sending, sources. */
export function useChatView() {
  const router = useRouter();
  const projectId = String(useParams().projectId);
  const chatId = useSearchParams().get('chat');

  const project = useProject(projectId);
  const chats = useChats(projectId);
  const chat = useChat(chatId);
  const actions = useChatActions(projectId);

  const [draft, setDraft] = useState('');
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  const select = (id: string | null) =>
    router.replace(`/projects/${projectId}/chat${id ? `?chat=${id}` : ''}`);

  // Open the most recent chat when none is selected.
  useEffect(() => {
    if (!chatId && chats.data && chats.data.length > 0) select(chats.data[0].id);
  }, [chatId, chats.data]); // eslint-disable-line react-hooks/exhaustive-deps

  // Keep the latest message in view.
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'end', behavior: 'smooth' });
  }, [chat.data?.messages.length, pendingQuestion]);

  const ask = async (question?: string) => {
    const content = (question ?? draft).trim();
    if (!content || actions.send.isPending) return;
    setPendingQuestion(content);
    setDraft('');
    try {
      let id = chatId;
      if (!id) {
        id = (await actions.create.mutateAsync()).id;
        select(id);
      }
      await actions.send.mutateAsync({ chatId: id, content });
    } catch {
      setDraft(content); // keep the question so the user can retry
    } finally {
      setPendingQuestion(null);
    }
  };

  const newChat = async () => {
    const created = await actions.create.mutateAsync();
    select(created.id);
  };

  const removeChat = (id: string) => actions.remove.mutate(id, {
    onSuccess: () => { if (id === chatId) select(null); },
  });

  const showSource = (n: number, c: Citation) => setEvidence({
    eyebrow: `Source [${n}]`, title: `${c.speaker_label} · ${c.transcript_title}`, citations: [c],
  });

  return {
    projectId,
    projectName: project.data?.name ?? 'Project',
    chats: chats.data ?? [],
    chatsLoading: chats.isLoading,
    chatId,
    chat: chat.data,
    chatLoading: !!chatId && chat.isLoading,
    select, newChat, removeChat,
    draft, setDraft, ask,
    sending: actions.send.isPending,
    pendingQuestion,
    sendError: (actions.send.error as Error | null)?.message ?? null,
    endRef,
    evidence, showSource, closeEvidence: () => setEvidence(null),
    goToProjects: () => router.push('/projects'),
    goToProject: () => router.push(`/projects/${projectId}`),
  };
}

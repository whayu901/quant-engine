// Server-state for project chats.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { chatRequests } from '@/store/requests/chat';

export const chatKeys = {
  all: ['chat'] as const,
  list: (projectId: string) => [...chatKeys.all, 'list', projectId] as const,
  detail: (id: string) => [...chatKeys.all, 'detail', id] as const,
};

export function useChats(projectId: string) {
  return useQuery({
    queryKey: chatKeys.list(projectId),
    queryFn: () => chatRequests.list(projectId),
    enabled: !!projectId,
  });
}

export function useChat(chatId: string | null) {
  return useQuery({
    queryKey: chatKeys.detail(chatId ?? ''),
    queryFn: () => chatRequests.get(chatId as string),
    enabled: !!chatId,
  });
}

export function useChatActions(projectId: string) {
  const qc = useQueryClient();
  const refreshList = () => qc.invalidateQueries({ queryKey: chatKeys.list(projectId) });
  return {
    create: useMutation({ mutationFn: () => chatRequests.create(projectId), onSuccess: refreshList }),
    send: useMutation({
      mutationFn: (v: { chatId: string; content: string }) => chatRequests.send(v.chatId, v.content),
      onSuccess: (detail) => { qc.setQueryData(chatKeys.detail(detail.id), detail); refreshList(); },
    }),
    remove: useMutation({ mutationFn: chatRequests.remove, onSuccess: refreshList }),
  };
}

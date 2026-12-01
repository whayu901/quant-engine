// Project chat requests — backend app/modules/chat/router.py.

import { apiClient } from '@/lib/api-client';
import type { ChatDetail, ChatSession } from '@/types/chat';

export const chatRequests = {
  list(projectId: string) {
    return apiClient.get<ChatSession[]>(`/projects/${projectId}/chats`);
  },
  create(projectId: string) {
    return apiClient.post<ChatSession>(`/projects/${projectId}/chats`, {});
  },
  get(chatId: string) {
    return apiClient.get<ChatDetail>(`/chats/${chatId}`);
  },
  /** Synchronous: resolves when the answer (with citations) is ready. */
  send(chatId: string, content: string) {
    return apiClient.post<ChatDetail>(`/chats/${chatId}/messages`, { content }, { timeout: 180_000 });
  },
  remove(chatId: string) {
    return apiClient.delete<{ deleted: string }>(`/chats/${chatId}`);
  },
};

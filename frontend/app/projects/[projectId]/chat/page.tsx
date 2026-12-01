import { Suspense } from 'react';
import { ChatView } from '@/views/chat/ChatView';

export default function ProjectChatPage() {
  return <Suspense><ChatView /></Suspense>;
}

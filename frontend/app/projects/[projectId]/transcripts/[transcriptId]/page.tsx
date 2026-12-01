import { Suspense } from 'react';
import { TranscriptView } from '@/views/transcripts/TranscriptView';

export default function TranscriptPage() {
  return <Suspense><TranscriptView /></Suspense>;
}

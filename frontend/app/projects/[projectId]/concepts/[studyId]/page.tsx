import { Suspense } from 'react';
import { ConceptResultsView } from '@/views/concepts/ConceptResultsView';

export default function ConceptTestPage() {
  return <Suspense><ConceptResultsView /></Suspense>;
}

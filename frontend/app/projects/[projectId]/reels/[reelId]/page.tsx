import { Suspense } from 'react';
import { ReelView } from '@/views/clips/ReelView';

export default function ReelPage() {
  return <Suspense><ReelView /></Suspense>;
}

import { Suspense } from 'react';
import { ProjectDetailView } from '@/views/projects/ProjectDetailView';

export default function ProjectDetailPage() {
  return <Suspense><ProjectDetailView /></Suspense>;
}

'use client';

import { useAppSelector } from '@/store/hooks';

/** Viewers/clients can watch clips and reels; researchers and admins create and edit them. */
export function useCanEdit(): boolean {
  const role = useAppSelector((s) => s.auth.user?.role) as string | undefined;
  return role !== 'viewer' && role !== 'client';
}

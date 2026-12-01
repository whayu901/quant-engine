'use client';

import { Suspense } from 'react';
import { ProtectedRoute } from '@/components/ProtectedRoute';
import { AppLayout } from '@/components/AppLayout';
import { SettingsView } from '@/views/settings/SettingsView';

export default function SettingsPage() {
  return (
    <ProtectedRoute>
      <AppLayout>
        <Suspense fallback={null}>
          <SettingsView />
        </Suspense>
      </AppLayout>
    </ProtectedRoute>
  );
}

'use client';

import { Box, CircularProgress } from '@mui/material';
import { ProtectedRoute } from '@/components/ProtectedRoute';
import { AppLayout } from '@/components/AppLayout';

/** Authenticated app chrome (auth guard + sidebar) for every in-app view. */
export function AppShell({ children }: { children: React.ReactNode }) {
  return <ProtectedRoute><AppLayout>{children}</AppLayout></ProtectedRoute>;
}

/** Full-width centred spinner used while a view's first query loads. */
export function PageLoader() {
  return (
    <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
      <CircularProgress size={56} />
    </Box>
  );
}

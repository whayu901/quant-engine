'use client';

import dynamic from 'next/dynamic';
import { Box, CircularProgress } from '@mui/material';

/** Leaflet touches `window`, so the map only renders client-side. */
const LazyInterviewMap = dynamic(() => import('./InterviewMap'), {
  ssr: false,
  loading: () => (
    <Box sx={{ height: 320, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <CircularProgress />
    </Box>
  ),
});

export default LazyInterviewMap;

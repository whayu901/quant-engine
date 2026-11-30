'use client';

import { Box, Card, CardContent, Typography } from '@mui/material';

export type StatColor = 'success' | 'error' | 'info' | 'warning' | 'primary';

interface StatCardProps {
  title: string;
  value: number | string;
  icon: React.ReactElement;
  color: StatColor;
  hint?: string;
}

/** KPI tile: icon, label, big number, optional caption. */
export function StatCard({ title, value, icon, color, hint }: StatCardProps) {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
          <Box sx={{ width: 44, height: 44, borderRadius: 2, mr: 2, display: 'flex',
                     alignItems: 'center', justifyContent: 'center',
                     backgroundColor: `${color}.light`, color: `${color}.main` }}>{icon}</Box>
          <Box>
            <Typography variant="body2" color="text.secondary">{title}</Typography>
            <Typography variant="h4" sx={{ fontWeight: 700 }}>{value}</Typography>
          </Box>
        </Box>
        {hint && <Typography variant="caption" color="text.secondary">{hint}</Typography>}
      </CardContent>
    </Card>
  );
}

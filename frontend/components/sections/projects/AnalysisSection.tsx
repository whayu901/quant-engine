'use client';

import {
  Box, Button, Paper, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography,
} from '@mui/material';
import { Add, GridOn } from '@mui/icons-material';
import { PageLoader } from '@/components/layouts/AppShell';
import { GridStatusChip } from '@/components/moleculs/analysis/GridStatusChip';
import type { GridSummary } from '@/types/analysis';

interface Props {
  grids: GridSummary[];
  loading: boolean;
  readyInterviewCount: number;
  onNew: () => void;
  onOpen: (gridId: string) => void;
}

/** Project → Analysis tab: the project's analysis grids. */
export function AnalysisSection({ grids, loading, readyInterviewCount, onNew, onOpen }: Props) {
  if (loading) return <PageLoader />;

  if (grids.length === 0) {
    return (
      <Paper variant="outlined" sx={{ textAlign: 'center', py: 8, px: 2 }}>
        <GridOn sx={{ fontSize: 56, color: 'text.disabled', mb: 1 }} />
        <Typography variant="h6" gutterBottom>No analysis yet</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 3, maxWidth: 520, mx: 'auto' }}>
          Write your research questions. Every participant gets an answer per question, backed by their own
          quotes, plus a question-by-question content analysis you can export to Word.
        </Typography>
        <Button variant="contained" startIcon={<Add />} onClick={onNew} disabled={readyInterviewCount === 0}>
          New analysis grid
        </Button>
        {readyInterviewCount === 0 && (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
            Add an interview first.
          </Typography>
        )}
      </Paper>
    );
  }

  return (
    <TableContainer component={Paper} variant="outlined">
      <Table>
        <TableHead>
          <TableRow>
            <TableCell>Analysis</TableCell>
            <TableCell align="right">Questions</TableCell>
            <TableCell align="right">Interviews</TableCell>
            <TableCell>Status</TableCell>
            <TableCell>Created</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {grids.map((g) => (
            <TableRow key={g.id} hover sx={{ cursor: 'pointer' }} onClick={() => onOpen(g.id)}>
              <TableCell sx={{ fontWeight: 600 }}>{g.name}</TableCell>
              <TableCell align="right">{g.question_count}</TableCell>
              <TableCell align="right">{g.interview_count}</TableCell>
              <TableCell><GridStatusChip grid={g} /></TableCell>
              <TableCell>{new Date(g.created_at).toLocaleString()}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <Box sx={{ p: 1.5, textAlign: 'right' }}>
        <Button size="small" startIcon={<Add />} onClick={onNew}>New analysis grid</Button>
      </Box>
    </TableContainer>
  );
}

'use client';

import {
  Box, Button, Paper, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography,
} from '@mui/material';
import { Add, CompareArrows } from '@mui/icons-material';
import { PageLoader } from '@/components/layouts/AppShell';
import { ConceptStatusChip } from '@/components/moleculs/concepts/ConceptStatusChip';
import type { StudySummary } from '@/types/concepts';

interface Props {
  tests: StudySummary[];
  loading: boolean;
  readyInterviewCount: number;
  onNew: () => void;
  onOpen: (id: string) => void;
}

/** Project → Concepts tab: the project's concept tests. */
export function ConceptsTab({ tests, loading, readyInterviewCount, onNew, onOpen }: Props) {
  if (loading) return <PageLoader />;

  if (tests.length === 0) {
    return (
      <Paper variant="outlined" sx={{ textAlign: 'center', py: 8, px: 2 }}>
        <CompareArrows sx={{ fontSize: 56, color: 'text.disabled', mb: 1 }} />
        <Typography variant="h6" gutterBottom>No concept tests yet</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 3, maxWidth: 560, mx: 'auto' }}>
          List the concepts you showed (Konsep A, B, C…). We find every participant&apos;s reaction to each one in
          the transcripts, with their own quotes, and show which concept won and why.
        </Typography>
        <Button variant="contained" startIcon={<Add />} onClick={onNew} disabled={readyInterviewCount === 0}>
          New concept test
        </Button>
        {readyInterviewCount === 0 && (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>Add an interview first.</Typography>
        )}
      </Paper>
    );
  }

  return (
    <TableContainer component={Paper} variant="outlined">
      <Table>
        <TableHead>
          <TableRow>
            <TableCell>Concept test</TableCell>
            <TableCell align="right">Concepts</TableCell>
            <TableCell align="right">Interviews</TableCell>
            <TableCell>Status</TableCell>
            <TableCell>Created</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {tests.map((t) => (
            <TableRow key={t.id} hover sx={{ cursor: 'pointer' }} onClick={() => onOpen(t.id)}>
              <TableCell sx={{ fontWeight: 600 }}>{t.name}</TableCell>
              <TableCell align="right">{t.concept_count}</TableCell>
              <TableCell align="right">{t.interview_count}</TableCell>
              <TableCell><ConceptStatusChip study={t} /></TableCell>
              <TableCell>{new Date(t.created_at).toLocaleString()}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <Box sx={{ p: 1.5, textAlign: 'right' }}>
        <Button size="small" startIcon={<Add />} onClick={onNew}>New concept test</Button>
      </Box>
    </TableContainer>
  );
}

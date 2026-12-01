'use client';

import {
  Alert, Box, Breadcrumbs, Button, Dialog, DialogActions, DialogContent, DialogContentText,
  DialogTitle, IconButton, Link as MuiLink, Paper, Tab, Table, TableBody, TableCell, TableContainer,
  TableHead, TableRow, Tabs, Tooltip, Typography,
} from '@mui/material';
import { Add, DeleteOutline, Forum, GraphicEq, Refresh, Notes } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { AddInterviewDialog } from '@/components/moleculs/transcripts/AddInterviewDialog';
import { GridFormDialog } from '@/components/moleculs/analysis/GridFormDialog';
import { ConceptFormDialog } from '@/components/moleculs/concepts/ConceptFormDialog';
import { ConceptsTab } from '@/views/concepts/ConceptsTab';
import { ClipsTab } from '@/views/clips/ClipsTab';
import { AnalysisSection } from '@/components/sections/projects/AnalysisSection';
import { TranscriptStatusChip } from '@/components/moleculs/transcripts/TranscriptStatusChip';
import { useProjectDetail } from './logic/useProjectDetail';

export function ProjectDetailView() {
  const vm = useProjectDetail();
  const { addDialog, deletion, gridDialog, conceptDialog } = vm;

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.error || !vm.project) {
    return <AppShell><Alert severity="error">{vm.error?.message ?? 'Project not found.'}</Alert></AppShell>;
  }

  return (
    <AppShell>
      <Breadcrumbs sx={{ mb: 1 }}>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProjects}>Projects</MuiLink>
        <Typography color="text.primary">{vm.project.name}</Typography>
      </Breadcrumbs>

      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', mb: 3, gap: 2, flexWrap: 'wrap' }}>
        <Box>
          <Typography variant="h4" sx={{ fontWeight: 700, mb: 0.5 }}>{vm.project.name}</Typography>
          {vm.project.description && <Typography color="text.secondary">{vm.project.description}</Typography>}
        </Box>
        {vm.tab === 'interviews'
          ? <Button variant="contained" startIcon={<Add />} onClick={addDialog.openDialog}>Add interview</Button>
          : vm.tab === 'analysis'
            ? <Button variant="contained" startIcon={<Add />} onClick={gridDialog.openDialog}
                      disabled={vm.readyInterviews.length === 0}>New analysis grid</Button>
            : vm.tab === 'concepts'
              ? <Button variant="contained" startIcon={<Add />} onClick={conceptDialog.openDialog}
                        disabled={vm.readyInterviews.length === 0}>New concept test</Button>
              : null}
      </Box>

      <Tabs value={vm.tab} onChange={(_e, t) => vm.setTab(t)} sx={{ mb: 3, borderBottom: 1, borderColor: 'divider' }}>
        <Tab value="interviews" label={`Interviews (${vm.transcripts.length})`} />
        <Tab value="analysis" label={`Analysis (${vm.grids.length})`} />
        <Tab value="concepts" label={`Concepts (${vm.conceptTests.length})`} />
        <Tab value="clips" label="Clips" />
        <Tab value="chat" label="Chat" />
      </Tabs>

      {vm.tab === 'analysis' && (
        <AnalysisSection grids={vm.grids} loading={vm.gridsLoading} readyInterviewCount={vm.readyInterviews.length}
                         onNew={gridDialog.openDialog} onOpen={vm.openGrid} />
      )}

      {vm.tab === 'concepts' && (
        <ConceptsTab tests={vm.conceptTests} loading={vm.conceptsLoading} readyInterviewCount={vm.readyInterviews.length}
                     onNew={conceptDialog.openDialog} onOpen={vm.openConcept} />
      )}

      {vm.tab === 'clips' && <ClipsTab projectId={vm.projectId} />}

      {vm.tab === 'interviews' && (<>

      {vm.transcribingCount > 0 && (
        <Alert severity="info" sx={{ mb: 2 }}>
          {vm.transcribingCount} recording{vm.transcribingCount > 1 ? 's are' : ' is'} being transcribed.
          This page updates automatically.
        </Alert>
      )}

      {vm.transcripts.length === 0 ? (
        <Paper variant="outlined" sx={{ textAlign: 'center', py: 8, px: 2 }}>
          <Forum sx={{ fontSize: 56, color: 'text.disabled', mb: 1 }} />
          <Typography variant="h6" gutterBottom>No interviews yet</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
            Upload a recording (we transcribe it and separate the speakers), a transcript file, or paste text.
          </Typography>
          <Button variant="contained" startIcon={<Add />} onClick={addDialog.openDialog}>Add interview</Button>
        </Paper>
      ) : (
        <TableContainer component={Paper} variant="outlined">
          <Table>
            <TableHead>
              <TableRow>
                <TableCell>Interview</TableCell>
                <TableCell>Method</TableCell>
                <TableCell>Language</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Added</TableCell>
                <TableCell align="right" />
              </TableRow>
            </TableHead>
            <TableBody>
              {vm.transcripts.map((t) => (
                <TableRow key={t.id} hover sx={{ cursor: 'pointer' }} onClick={() => vm.openTranscript(t)}>
                  <TableCell sx={{ fontWeight: 600 }}>{t.title}</TableCell>
                  <TableCell>{t.method}</TableCell>
                  <TableCell sx={{ textTransform: 'uppercase' }}>{t.language || '—'}</TableCell>
                  <TableCell><TranscriptStatusChip transcript={t} /></TableCell>
                  <TableCell>{new Date(t.created_at).toLocaleString()}</TableCell>
                  <TableCell align="right" onClick={(e) => e.stopPropagation()} sx={{ whiteSpace: 'nowrap' }}>
                    {t.transcription_status === 'error' && (
                      <Tooltip title="Retry transcription">
                        <span>
                          <IconButton size="small" disabled={vm.retrying} onClick={() => vm.retry(t)}>
                            <Refresh fontSize="small" />
                          </IconButton>
                        </span>
                      </Tooltip>
                    )}
                    <Tooltip title="Delete interview">
                      <IconButton size="small" onClick={() => vm.deletion.ask(t)}><DeleteOutline fontSize="small" /></IconButton>
                    </Tooltip>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}

      <Box sx={{ display: 'flex', gap: 3, mt: 2, color: 'text.secondary' }}>
        <Typography variant="caption" sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
          <GraphicEq fontSize="inherit" /> Recordings are transcribed with speaker separation
        </Typography>
        <Typography variant="caption" sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
          <Notes fontSize="inherit" /> Text transcripts: “NAME: …” lines become speaker turns
        </Typography>
      </Box>
      </>)}

      <GridFormDialog open={gridDialog.open} mode="create" busy={gridDialog.busy} error={gridDialog.error}
                      interviews={vm.readyInterviews} onClose={gridDialog.close} onSubmit={gridDialog.submit} />

      <ConceptFormDialog open={conceptDialog.open} mode="create" busy={conceptDialog.busy} error={conceptDialog.error}
                         interviews={vm.readyInterviews} onClose={conceptDialog.close} onSubmit={conceptDialog.submit} />

      <AddInterviewDialog open={addDialog.open} busy={addDialog.busy} error={addDialog.error}
                          onClose={addDialog.close} onSubmit={addDialog.submit} />

      <Dialog open={!!deletion.target} onClose={deletion.cancel}>
        <DialogTitle>Delete “{deletion.target?.title}”?</DialogTitle>
        <DialogContent>
          <DialogContentText>The transcript and its analyses will be permanently deleted.</DialogContentText>
          {deletion.error && <Alert severity="error" sx={{ mt: 2 }}>{deletion.error}</Alert>}
        </DialogContent>
        <DialogActions>
          <Button onClick={deletion.cancel}>Cancel</Button>
          <Button color="error" variant="contained" onClick={deletion.confirm} disabled={deletion.busy}>
            {deletion.busy ? 'Deleting…' : 'Delete'}
          </Button>
        </DialogActions>
      </Dialog>
    </AppShell>
  );
}

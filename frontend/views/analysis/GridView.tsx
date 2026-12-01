'use client';

import {
  Alert, Box, Breadcrumbs, Button, ButtonBase, Card, CardContent, Chip, CircularProgress, Dialog,
  DialogActions, DialogContent, DialogContentText, DialogTitle, LinearProgress, Link as MuiLink, Menu, MenuItem, ListItemIcon, Paper,
  Stack, Tab, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Tabs, Typography,
} from '@mui/material';
import { ArrowDropDown, DeleteOutline, Description, Download, Edit, FormatQuote, Refresh, Slideshow, VisibilityOff } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { GeminiDataWarning } from '@/components/moleculs/ai/AiModeChip';
import { EvidenceDrawer } from '@/components/moleculs/analysis/EvidenceDrawer';
import { GridFormDialog } from '@/components/moleculs/analysis/GridFormDialog';
import { GridStatusChip } from '@/components/moleculs/analysis/GridStatusChip';
import { useGridView } from './logic/useGridView';

const COL_WIDTH = 280;

export function GridView() {
  const vm = useGridView();

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.error || !vm.grid) return <AppShell><Alert severity="error">{vm.error?.message ?? 'Analysis not found.'}</Alert></AppShell>;
  const g = vm.grid;
  const pct = g.progress.total ? (100 * g.progress.done) / g.progress.total : 0;

  return (
    <AppShell>
      <Breadcrumbs sx={{ mb: 1 }}>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProjects}>Projects</MuiLink>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProject}>{vm.projectName}</MuiLink>
        <Typography color="text.primary">{g.name}</Typography>
      </Breadcrumbs>

      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 2, flexWrap: 'wrap', mb: 2 }}>
        <Stack direction="row" spacing={1.5} alignItems="center" sx={{ flexWrap: 'wrap', rowGap: 1 }}>
          <Typography variant="h4" sx={{ fontWeight: 700 }}>{g.name}</Typography>
          <GridStatusChip grid={g} />
        </Stack>
        <Stack direction="row" spacing={1}>
          <Button startIcon={<Edit />} onClick={vm.edit.openDialog} disabled={vm.busy}>Edit questions</Button>
          {g.status === 'done' && (
            <>
              <Button variant="outlined" disabled={vm.exporting}
                      startIcon={vm.exporting ? <CircularProgress size={16} /> : <Download />} endIcon={<ArrowDropDown />}
                      onClick={(e) => vm.exportMenu.open(e.currentTarget)}>Export</Button>
              <Menu anchorEl={vm.exportMenu.anchor} open={!!vm.exportMenu.anchor} onClose={vm.exportMenu.close}>
                <MenuItem onClick={() => vm.exportAs('docx')}>
                  <ListItemIcon><Description fontSize="small" /></ListItemIcon>Word (.docx)
                </MenuItem>
                <MenuItem onClick={() => vm.exportAs('docx', true)}>
                  <ListItemIcon><VisibilityOff fontSize="small" /></ListItemIcon>Word — masked (UU PDP)
                </MenuItem>
                <MenuItem onClick={() => vm.exportAs('pptx')}>
                  <ListItemIcon><Slideshow fontSize="small" /></ListItemIcon>PowerPoint (.pptx)
                </MenuItem>
                <MenuItem onClick={() => vm.exportAs('pptx', true)}>
                  <ListItemIcon><VisibilityOff fontSize="small" /></ListItemIcon>PowerPoint — masked (UU PDP)
                </MenuItem>
              </Menu>
            </>
          )}
          <Button startIcon={<Refresh />} onClick={vm.rerun} disabled={vm.busy || vm.rerunning}>Re-run</Button>
          <Button color="error" startIcon={<DeleteOutline />} onClick={vm.deletion.ask}>Delete</Button>
        </Stack>
      </Box>

      <Typography color="text.secondary" sx={{ mb: 2 }}>
        {g.question_count} question{g.question_count === 1 ? '' : 's'} · {g.interview_count} interview
        {g.interview_count === 1 ? '' : 's'} · {g.participants.length} participant{g.participants.length === 1 ? '' : 's'}
      </Typography>

      {vm.busy && (
        <Alert severity="info" icon={<CircularProgress size={18} />} sx={{ mb: 3 }}>
          Analysing interviews… {g.progress.done} of {g.progress.total} steps done. This page updates automatically.
          <LinearProgress variant="determinate" value={pct} sx={{ mt: 1 }} />
        </Alert>
      )}
      {g.status === 'error' && (
        <Alert severity="error" sx={{ mb: 3 }}
               action={<Button color="inherit" size="small" onClick={vm.rerun}>Try again</Button>}>
          {g.error || 'The analysis failed.'}
        </Alert>
      )}
      {g.status === 'done' && g.mode === 'extractive' && (
        <Alert severity="warning" sx={{ mb: 3 }}>
          Extractive mode: no API key is configured for the selected AI provider, so each cell shows the
          participant&apos;s most relevant turn instead of an AI summary. Set <code>LLM_PROVIDER</code> and its key
          (<code>GEMINI_API_KEY</code> or <code>ANTHROPIC_API_KEY</code>) in <code>.env</code> and re-run.
        </Alert>
      )}
      {g.status === 'done' && <GeminiDataWarning mode={g.mode} />}
      {vm.exportError && <Alert severity="error" sx={{ mb: 3 }} onClose={vm.dismissExportError}>{vm.exportError}</Alert>}
      {vm.actionError && <Alert severity="error" sx={{ mb: 3 }}>{vm.actionError}</Alert>}

      <Tabs value={vm.tab} onChange={(_e, t) => vm.setTab(t)} sx={{ mb: 3, borderBottom: 1, borderColor: 'divider' }}>
        <Tab value="grid" label="Grid" />
        <Tab value="report" label="Content analysis" disabled={g.status !== 'done'} />
      </Tabs>

      {vm.tab === 'grid' && (
        <TableContainer component={Paper} variant="outlined" sx={{ maxHeight: '70vh' }}>
          <Table stickyHeader size="small" sx={{ tableLayout: 'fixed', minWidth: 220 + COL_WIDTH * g.questions.length }}>
            <TableHead>
              <TableRow>
                <TableCell sx={{ width: 220, position: 'sticky', left: 0, zIndex: 3, bgcolor: 'background.paper' }}>
                  Participant
                </TableCell>
                {g.questions.map((q, i) => (
                  <TableCell key={q.id} sx={{ width: COL_WIDTH, verticalAlign: 'bottom' }}>
                    <Typography variant="caption" color="text.secondary">Q{i + 1}</Typography>
                    <Typography variant="body2" sx={{ fontWeight: 600 }}>{q.text}</Typography>
                  </TableCell>
                ))}
              </TableRow>
            </TableHead>
            <TableBody>
              {g.participants.length === 0 && (
                <TableRow><TableCell colSpan={g.questions.length + 1}>
                  <Typography color="text.secondary" sx={{ py: 3, textAlign: 'center' }}>
                    {vm.busy ? 'Results appear as each interview is analysed.' : 'No participant turns found in these interviews.'}
                  </Typography>
                </TableCell></TableRow>
              )}
              {g.participants.map((p) => (
                <TableRow key={p.id}>
                  <TableCell sx={{ position: 'sticky', left: 0, zIndex: 1, bgcolor: 'background.paper', verticalAlign: 'top' }}>
                    <Typography variant="body2" sx={{ fontWeight: 700 }}>{p.label}</Typography>
                    <Typography variant="caption" color="text.secondary">{p.transcript_title}</Typography>
                  </TableCell>
                  {g.questions.map((q) => {
                    const c = vm.cellFor(p, q.id);
                    if (!c || c.status !== 'answered') {
                      return (
                        <TableCell key={q.id} sx={{ verticalAlign: 'top' }}>
                          <Typography variant="caption" color="text.disabled">{c ? 'Not discussed' : '…'}</Typography>
                        </TableCell>
                      );
                    }
                    return (
                      <TableCell key={q.id} sx={{ verticalAlign: 'top', p: 0 }}>
                        <ButtonBase onClick={() => vm.showCell(p, c)}
                                    sx={{ display: 'block', textAlign: 'left', width: '100%', p: 1.5, borderRadius: 1,
                                          '&:hover': { bgcolor: 'action.hover' } }}>
                          <Typography variant="body2" sx={{ display: '-webkit-box', WebkitLineClamp: 4,
                                                             WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                            {c.summary}
                          </Typography>
                          <Typography variant="caption" color="primary" sx={{ display: 'inline-flex', alignItems: 'center', mt: 0.5 }}>
                            <FormatQuote sx={{ fontSize: 14, mr: 0.25 }} />
                            {c.citations.length} quote{c.citations.length === 1 ? '' : 's'}
                          </Typography>
                        </ButtonBase>
                      </TableCell>
                    );
                  })}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}

      {vm.tab === 'report' && (
        vm.reportLoading || !vm.report ? <PageLoader /> : (
          <Stack spacing={3}>
            <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{ flexWrap: 'wrap', gap: 1 }}>
              <Typography color="text.secondary">
                Question-by-question synthesis across {vm.report.participants} participants in {vm.report.interviews} interviews.
                Click a point to see its quotes.
              </Typography>
            </Stack>
            {vm.report.questions.map((q, i) => {
              const cov = q.coverage.total ? (100 * q.coverage.discussed) / q.coverage.total : 0;
              return (
                <Card key={q.id} variant="outlined"><CardContent>
                  <Typography variant="overline" color="text.secondary">Question {i + 1}</Typography>
                  <Typography variant="h6" sx={{ fontWeight: 700, mb: 1.5 }}>{q.text}</Typography>
                  <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 2, maxWidth: 420 }}>
                    <LinearProgress variant="determinate" value={cov} sx={{ flex: 1, height: 6, borderRadius: 3 }} />
                    <Typography variant="caption" color="text.secondary" sx={{ whiteSpace: 'nowrap' }}>
                      {q.coverage.discussed} of {q.coverage.total} participants
                    </Typography>
                  </Stack>
                  {q.summary && <Typography sx={{ mb: 2, lineHeight: 1.7 }}>{q.summary}</Typography>}
                  <Stack spacing={1}>
                    {q.points.map((pt, j) => (
                      <ButtonBase key={j} onClick={() => vm.showPoint(q, pt)}
                                  sx={{ justifyContent: 'space-between', alignItems: 'flex-start', textAlign: 'left',
                                        gap: 2, p: 1.25, borderRadius: 1.5, border: 1, borderColor: 'divider',
                                        '&:hover': { bgcolor: 'action.hover' } }}>
                        <Typography variant="body2">• {pt.text}</Typography>
                        <Chip size="small" icon={<FormatQuote />} label={pt.citations.length} variant="outlined" />
                      </ButtonBase>
                    ))}
                    {q.points.length === 0 && (
                      <Typography variant="body2" color="text.secondary">No key points.</Typography>
                    )}
                  </Stack>
                </CardContent></Card>
              );
            })}
            {vm.report.questions.length === 0 && (
              <Paper variant="outlined" sx={{ p: 4, textAlign: 'center' }}>
                <Description sx={{ fontSize: 48, color: 'text.disabled' }} />
                <Typography color="text.secondary">No content analysis yet. Run the grid first.</Typography>
              </Paper>
            )}
          </Stack>
        )
      )}

      <EvidenceDrawer evidence={vm.evidence} projectId={vm.projectId} onClose={vm.closeEvidence} />

      <GridFormDialog open={vm.edit.open} mode="edit" busy={vm.edit.busy} onClose={vm.edit.close} onSubmit={vm.edit.submit}
                      initial={{ name: g.name, questions: g.questions.map((q) => q.text) }} />

      <Dialog open={vm.deletion.open} onClose={vm.deletion.cancel}>
        <DialogTitle>Delete “{g.name}”?</DialogTitle>
        <DialogContent>
          <DialogContentText>The grid and its content analysis are deleted. Interviews are not affected.</DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={vm.deletion.cancel}>Cancel</Button>
          <Button color="error" variant="contained" onClick={vm.deletion.confirm} disabled={vm.deletion.busy}>Delete</Button>
        </DialogActions>
      </Dialog>
    </AppShell>
  );
}

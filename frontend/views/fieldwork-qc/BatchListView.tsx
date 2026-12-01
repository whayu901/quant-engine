'use client';

import {
  Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, IconButton,
  MenuItem, Paper, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow,
  TextField, Tooltip, Typography,
} from '@mui/material';
import { Add, FactCheck, PlayArrow, Search, Upload } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { batchStatusColor } from '@/helpers/fieldwork/qcStatus';
import { ImportWizardDialog } from '@/components/moleculs/fieldwork/ImportWizardDialog';
import { useBatchList } from './logic/useBatchList';

export function BatchListView() {
  const vm = useBatchList();
  const { dialog } = vm;

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.error) {
    return <AppShell><Alert severity="error">Failed to load QC batches. Please try again.</Alert></AppShell>;
  }

  return (
    <AppShell>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', mb: 4 }}>
        <Box>
          <Typography variant="h4" sx={{ fontWeight: 700, mb: 0.5 }}>Fieldwork QC</Typography>
          <Typography variant="body1" color="text.secondary">
            Verify data-collection integrity: interview-happened checks, anti-curbstoning, registrant validation.
          </Typography>
        </Box>
        <Button variant="contained" startIcon={<Add />} onClick={dialog.openDialog}>New batch</Button>
      </Box>

      {vm.batches.length === 0 ? (
        <Box sx={{ textAlign: 'center', py: 10 }}>
          <FactCheck sx={{ fontSize: 64, color: 'text.disabled', mb: 2 }} />
          <Typography variant="h6" gutterBottom>No QC batches yet</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
            Create a batch, import a fielding file (CSV/XLSX), then run the detectors.
          </Typography>
          <Button variant="contained" startIcon={<Add />} onClick={dialog.openDialog}>New batch</Button>
        </Box>
      ) : (
        <TableContainer component={Paper} variant="outlined">
          <Table>
            <TableHead>
              <TableRow>
                <TableCell>Name</TableCell>
                <TableCell>Source</TableCell>
                <TableCell>Status</TableCell>
                <TableCell align="right">Interviews</TableCell>
                <TableCell align="right">Flags</TableCell>
                <TableCell>Created</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {vm.batches.map((b) => (
                <TableRow key={b.id} hover sx={{ cursor: 'pointer' }} onClick={() => vm.openBatch(b.id)}>
                  <TableCell sx={{ fontWeight: 600 }}>{b.name}</TableCell>
                  <TableCell sx={{ textTransform: 'uppercase', fontSize: 12 }}>{b.source}</TableCell>
                  <TableCell>
                    <Chip size="small" label={b.status} color={batchStatusColor(b.status)}
                          sx={{ textTransform: 'capitalize' }} />
                  </TableCell>
                  <TableCell align="right">{b.result_summary?.interviews ?? '—'}</TableCell>
                  <TableCell align="right">{b.result_summary?.flags_total ?? '—'}</TableCell>
                  <TableCell>{new Date(b.created_at).toLocaleDateString()}</TableCell>
                  <TableCell align="right" onClick={(e) => e.stopPropagation()}>
                    <Tooltip title="Import CSV/XLSX (SurveyToGo, k-oins…) & run">
                      <IconButton size="small" onClick={() => vm.openImportWizard(b.id)}><Upload fontSize="small" /></IconButton>
                    </Tooltip>
                    <Tooltip title="Re-run detectors">
                      <IconButton size="small" onClick={() => vm.rerun(b.id)}><PlayArrow fontSize="small" /></IconButton>
                    </Tooltip>
                    <Tooltip title="Open dashboard">
                      <IconButton size="small" onClick={() => vm.openBatch(b.id)}><Search fontSize="small" /></IconButton>
                    </Tooltip>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}

      <ImportWizardDialog vm={vm.importWizard} />

      <input ref={vm.fileInputRef} type="file" accept=".csv,.xlsx,.xls" hidden onChange={vm.onFileChosen} />

      <Dialog open={dialog.open} onClose={dialog.closeDialog} fullWidth maxWidth="sm">
        <DialogTitle>New QC batch</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField label="Batch name" value={dialog.name} onChange={(e) => dialog.setName(e.target.value)}
                       fullWidth autoFocus />
            {vm.projects.length > 0 ? (
              <TextField select label="Project" value={dialog.projectId}
                         onChange={(e) => dialog.setProjectId(e.target.value)} fullWidth>
                {vm.projects.map((p) => <MenuItem key={p.id} value={p.id}>{p.name}</MenuItem>)}
              </TextField>
            ) : (
              <TextField label="Project ID" value={dialog.projectId}
                         onChange={(e) => dialog.setProjectId(e.target.value)} fullWidth
                         helperText="No project list available — paste a project ID" />
            )}
            {dialog.createFailed && <Alert severity="error">Could not create batch.</Alert>}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={dialog.closeDialog}>Cancel</Button>
          <Button variant="contained" onClick={dialog.create} disabled={!dialog.canCreate}>Create</Button>
        </DialogActions>
      </Dialog>
    </AppShell>
  );
}

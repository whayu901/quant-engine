'use client';

import {
  Alert, Box, Button, Card, CardActionArea, CardContent, Dialog, DialogActions, DialogContent,
  DialogContentText, DialogTitle, IconButton, InputAdornment, Stack, TextField, Tooltip, Typography,
} from '@mui/material';
import { Add, DeleteOutline, FolderOpen, Search } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { useProjectList } from './logic/useProjectList';

export function ProjectListView() {
  const vm = useProjectList();
  const { dialog, deletion } = vm;

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.error) return <AppShell><Alert severity="error">Failed to load projects: {vm.error.message}</Alert></AppShell>;

  return (
    <AppShell>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', mb: 3, gap: 2, flexWrap: 'wrap' }}>
        <Box>
          <Typography variant="h4" sx={{ fontWeight: 700, mb: 0.5 }}>Projects</Typography>
          <Typography color="text.secondary">
            One project per study. Add interviews (recordings or transcripts) inside a project.
          </Typography>
        </Box>
        <Button variant="contained" startIcon={<Add />} onClick={dialog.openDialog}>New project</Button>
      </Box>

      {vm.total > 0 && (
        <TextField placeholder="Search projects…" value={vm.search} onChange={(e) => vm.setSearch(e.target.value)}
                   fullWidth sx={{ mb: 3, maxWidth: 480 }}
                   InputProps={{ startAdornment: <InputAdornment position="start"><Search /></InputAdornment> }} />
      )}

      {vm.projects.length === 0 ? (
        <Box sx={{ textAlign: 'center', py: 10 }}>
          <FolderOpen sx={{ fontSize: 64, color: 'text.disabled', mb: 2 }} />
          <Typography variant="h6" gutterBottom>{vm.total ? 'No project matches your search' : 'No projects yet'}</Typography>
          {!vm.total && (
            <Button variant="contained" startIcon={<Add />} onClick={dialog.openDialog} sx={{ mt: 2 }}>
              Create your first project
            </Button>
          )}
        </Box>
      ) : (
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', md: 'repeat(3, 1fr)' }, gap: 2 }}>
          {vm.projects.map((p) => (
            <Card key={p.id} variant="outlined" sx={{ position: 'relative' }}>
              <CardActionArea onClick={() => vm.openProject(p.id)} sx={{ height: '100%' }}>
                <CardContent sx={{ pr: 6 }}>
                  <Stack direction="row" spacing={1.5} alignItems="center" sx={{ mb: 1 }}>
                    <FolderOpen color="primary" />
                    <Typography variant="h6" sx={{ fontWeight: 600 }} noWrap>{p.name}</Typography>
                  </Stack>
                  <Typography variant="body2" color="text.secondary" sx={{ minHeight: 40 }}>
                    {p.description || 'No description'}
                  </Typography>
                  <Typography variant="caption" color="text.secondary">
                    Created {new Date(p.created_at).toLocaleDateString()}
                  </Typography>
                </CardContent>
              </CardActionArea>
              <Tooltip title="Delete project">
                <IconButton size="small" sx={{ position: 'absolute', top: 8, right: 8 }}
                            onClick={() => deletion.ask(p)}><DeleteOutline fontSize="small" /></IconButton>
              </Tooltip>
            </Card>
          ))}
        </Box>
      )}

      <Dialog open={dialog.open} onClose={dialog.closeDialog} fullWidth maxWidth="sm">
        <DialogTitle>New project</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            <TextField label="Name" value={dialog.name} onChange={(e) => dialog.setName(e.target.value)}
                       autoFocus fullWidth placeholder="e.g. Kemasan Teh Botol — Jakarta & Surabaya" />
            <TextField label="Description" value={dialog.description}
                       onChange={(e) => dialog.setDescription(e.target.value)} fullWidth multiline minRows={3} />
            {dialog.error && <Alert severity="error">{dialog.error}</Alert>}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={dialog.closeDialog}>Cancel</Button>
          <Button variant="contained" onClick={dialog.create} disabled={!dialog.name.trim() || dialog.busy}>
            {dialog.busy ? 'Creating…' : 'Create'}
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={!!deletion.target} onClose={deletion.cancel}>
        <DialogTitle>Delete “{deletion.target?.name}”?</DialogTitle>
        <DialogContent>
          <DialogContentText>
            This permanently deletes the project and all of its transcripts and analyses.
          </DialogContentText>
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

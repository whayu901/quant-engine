'use client';

import {
  Alert, Box, Breadcrumbs, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogContentText,
  DialogTitle, LinearProgress, Link as MuiLink, Stack, Typography,
} from '@mui/material';
import { DeleteOutline, Edit, Refresh } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { GeminiDataWarning } from '@/components/moleculs/ai/AiModeChip';
import { EvidenceDrawer } from '@/components/moleculs/analysis/EvidenceDrawer';
import { ConceptFormDialog } from '@/components/moleculs/concepts/ConceptFormDialog';
import { ConceptMatrix } from '@/components/moleculs/concepts/ConceptMatrix';
import { ConceptScorecard } from '@/components/moleculs/concepts/ConceptScorecard';
import { ConceptStatusChip } from '@/components/moleculs/concepts/ConceptStatusChip';
import { PreferredBanner } from '@/components/moleculs/concepts/PreferredBanner';
import { useConceptResultsView } from './logic/useConceptResults';

export function ConceptResultsView() {
  const vm = useConceptResultsView();

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.error || !vm.study) return <AppShell><Alert severity="error">{vm.error?.message ?? 'Concept test not found.'}</Alert></AppShell>;
  const s = vm.study;
  const pct = s.progress.total ? (100 * s.progress.done) / s.progress.total : 0;
  const cols = Math.min(Math.max(s.scorecards.length, 1), 3);

  return (
    <AppShell>
      <Breadcrumbs sx={{ mb: 1 }}>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProjects}>Projects</MuiLink>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToProject}>{vm.projectName}</MuiLink>
        <Typography color="text.primary">{s.name}</Typography>
      </Breadcrumbs>

      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 2, flexWrap: 'wrap', mb: 2 }}>
        <Stack direction="row" spacing={1.5} alignItems="center" sx={{ flexWrap: 'wrap', rowGap: 1 }}>
          <Typography variant="h4" sx={{ fontWeight: 700 }}>{s.name}</Typography>
          <ConceptStatusChip study={s} />
        </Stack>
        <Stack direction="row" spacing={1}>
          <Button startIcon={<Edit />} onClick={vm.edit.openDialog} disabled={vm.busy}>Edit</Button>
          <Button startIcon={<Refresh />} onClick={vm.rerun} disabled={vm.busy || vm.rerunning}>Re-run</Button>
          <Button color="error" startIcon={<DeleteOutline />} onClick={vm.deletion.ask}>Delete</Button>
        </Stack>
      </Box>

      <Typography color="text.secondary" sx={{ mb: 2 }}>
        {s.concept_count} concept{s.concept_count === 1 ? '' : 's'} · {s.interview_count} interview
        {s.interview_count === 1 ? '' : 's'} · {s.participants.length} participant{s.participants.length === 1 ? '' : 's'}
      </Typography>

      {vm.busy && (
        <Alert severity="info" icon={<CircularProgress size={18} />} sx={{ mb: 3 }}>
          Analysing interviews… {s.progress.done} of {s.progress.total} steps done. This page updates automatically.
          <LinearProgress variant="determinate" value={pct} sx={{ mt: 1 }} />
        </Alert>
      )}
      {s.status === 'error' && (
        <Alert severity="error" sx={{ mb: 3 }} action={<Button color="inherit" size="small" onClick={vm.rerun}>Try again</Button>}>
          {s.error || 'The concept test failed.'}
        </Alert>
      )}
      {s.status === 'done' && s.mode === 'extractive' && (
        <Alert severity="warning" sx={{ mb: 3 }}>
          Extractive mode: no API key is configured for the selected AI provider, so each cell only shows the
          participant&apos;s turns that mention the concept (by name or alias). There is no sentiment, rating,
          summary or preferred concept. Set <code>LLM_PROVIDER</code> and its key in <code>.env</code> and re-run.
        </Alert>
      )}
      {s.status === 'done' && <GeminiDataWarning mode={s.mode} />}
      {vm.actionError && <Alert severity="error" sx={{ mb: 3 }}>{vm.actionError}</Alert>}

      {s.status === 'done' && (
        <Stack spacing={4}>
          <PreferredBanner overall={s.overall} participants={s.participants} extractive={s.mode === 'extractive'}
                           onClaim={vm.showClaim} onPreference={vm.showPreference} />

          <Box>
            <Typography variant="h6" sx={{ fontWeight: 700, mb: 1.5 }}>Scorecard</Typography>
            <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: `repeat(${cols}, minmax(0, 1fr))` } }}>
              {s.scorecards.map((c) => (
                <ConceptScorecard key={c.concept_id} card={c} concept={s.concepts.find((x) => x.id === c.concept_id)}
                                  preferred={s.overall.preferred_concept_id === c.concept_id} onTheme={vm.showTheme} />
              ))}
            </Box>
          </Box>

          <Box sx={{ minWidth: 0 }}>
            <Typography variant="h6" sx={{ fontWeight: 700, mb: 0.5 }}>Participants × concepts</Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
              Click a cell to read the participant&apos;s own words.
            </Typography>
            <ConceptMatrix concepts={s.concepts} participants={s.participants} cellFor={vm.cellFor}
                           busy={vm.busy} onCell={vm.showCell} />
          </Box>
        </Stack>
      )}

      <EvidenceDrawer evidence={vm.evidence} projectId={vm.projectId} onClose={vm.closeEvidence} />

      <ConceptFormDialog open={vm.edit.open} mode="edit" busy={vm.edit.busy} error={vm.edit.error}
                         interviews={vm.edit.interviews} initial={vm.edit.initial}
                         onClose={vm.edit.close} onSubmit={vm.edit.submit} />

      <Dialog open={vm.deletion.open} onClose={vm.deletion.cancel}>
        <DialogTitle>Delete “{s.name}”?</DialogTitle>
        <DialogContent>
          <DialogContentText>The concept test and its results are deleted. Interviews are not affected.</DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={vm.deletion.cancel}>Cancel</Button>
          <Button color="error" variant="contained" onClick={vm.deletion.confirm} disabled={vm.deletion.busy}>Delete</Button>
        </DialogActions>
      </Dialog>
    </AppShell>
  );
}

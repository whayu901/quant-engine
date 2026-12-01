'use client';

import {
  Alert, Box, Breadcrumbs, Button, Card, CardContent, Chip, Link as MuiLink, Stack,
  Table, TableBody, TableCell, TableRow, Tooltip, Typography,
} from '@mui/material';
import { ArrowBack, GraphicEq, OpenInNew } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { AuditReasonDialog } from '@/components/moleculs/fieldwork/AuditReasonDialog';
import { AuditTimeline } from '@/components/moleculs/fieldwork/AuditTimeline';
import { FlagCard } from '@/components/moleculs/fieldwork/FlagCard';
import InterviewMap from '@/components/moleculs/fieldwork/LazyInterviewMap';
import { qcStatusColor } from '@/helpers/fieldwork/qcStatus';
import { useInterviewDetail } from './logic/useInterviewDetail';

export function InterviewDetailView() {
  const vm = useInterviewDetail();

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.error || !vm.iv) return <AppShell><Alert severity="error">Failed to load this interview.</Alert></AppShell>;
  const iv = vm.iv;
  const title = iv.external_id ?? iv.id;

  return (
    <AppShell>
      <Breadcrumbs sx={{ mb: 1 }}>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToBatches}>Fieldwork QC</MuiLink>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToBatch}>{vm.batchName}</MuiLink>
        <Typography color="text.primary">{title}</Typography>
      </Breadcrumbs>

      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Stack direction="row" spacing={2} alignItems="center">
          <Typography variant="h4" sx={{ fontWeight: 700 }}>{title}</Typography>
          <Chip label={iv.qc_status} color={qcStatusColor(iv.qc_status)} sx={{ textTransform: 'capitalize' }} />
          {iv.qc_score != null && <Chip variant="outlined" label={`score ${iv.qc_score.toFixed(2)}`} />}
        </Stack>
        <Button startIcon={<ArrowBack />} onClick={vm.goToBatch}>Back</Button>
      </Box>

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 3, mb: 3 }}>
        <Card><CardContent>
          <Typography variant="h6" gutterBottom>Metadata</Typography>
          <Table size="small"><TableBody>
            <TableRow><TableCell>Interviewer</TableCell><TableCell>{iv.interviewer_id ?? '—'}</TableCell></TableRow>
            <TableRow><TableCell>Respondent ref</TableCell><TableCell>{iv.respondent_ref ?? '—'}</TableCell></TableRow>
            <TableRow><TableCell>Duration (s)</TableCell><TableCell>{iv.duration_sec ?? '—'}</TableCell></TableRow>
            <TableRow><TableCell>Started</TableCell><TableCell>{iv.started_at ?? '—'}</TableCell></TableRow>
            <TableRow>
              <TableCell>GPS</TableCell>
              <TableCell>
                {vm.hasGps ? (
                  <Stack direction="row" spacing={1} alignItems="center">
                    <span>{iv.gps_lat}, {iv.gps_lng}</span>
                    <Tooltip title="Open in Google Maps">
                      <MuiLink href={`https://www.google.com/maps?q=${iv.gps_lat},${iv.gps_lng}`}
                               target="_blank" rel="noopener" sx={{ display: 'inline-flex' }}>
                        <OpenInNew fontSize="small" />
                      </MuiLink>
                    </Tooltip>
                  </Stack>
                ) : 'No GPS captured'}
              </TableCell>
            </TableRow>
            <TableRow>
              <TableCell>Audio</TableCell>
              <TableCell>
                {iv.audio_ref ? (
                  <Stack direction="row" spacing={1} alignItems="center">
                    <code style={{ fontSize: 12 }}>{iv.audio_ref}</code>
                    <Button size="small" variant="outlined" disabled startIcon={<GraphicEq />}>Play</Button>
                    <Typography variant="caption" color="text.secondary">(Phase 5)</Typography>
                  </Stack>
                ) : '—'}
              </TableCell>
            </TableRow>
          </TableBody></Table>
        </CardContent></Card>

        <Card><CardContent>
          <Typography variant="h6" gutterBottom>Location</Typography>
          {vm.hasGps
            ? <InterviewMap points={vm.mapPoints} bbox={vm.bbox} height={300} />
            : <Typography variant="body2" color="text.secondary">No GPS captured for this interview.</Typography>}
        </CardContent></Card>
      </Box>

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 3 }}>
        <Card><CardContent>
          <Typography variant="h6" gutterBottom>Answers</Typography>
          {vm.answers.length === 0 ? <Typography variant="body2" color="text.secondary">No answers.</Typography> : (
            <Table size="small"><TableBody>
              {vm.answers.map(({ key, value }) => (
                <TableRow key={key}>
                  <TableCell sx={{ width: '40%', color: 'text.secondary' }}>{key}</TableCell>
                  <TableCell>{value}</TableCell>
                </TableRow>
              ))}
            </TableBody></Table>
          )}
        </CardContent></Card>

        <Card><CardContent>
          <Typography variant="h6" gutterBottom>QC flags ({vm.flags.length})</Typography>
          {vm.flags.length === 0 ? <Typography variant="body2" color="text.secondary">No flags — clean.</Typography> : (
            <Stack spacing={2}>
              {vm.flags.map((f) => (
                <FlagCard key={f.id} flag={f} selfRef={iv.external_id} disabled={vm.resolving}
                          onConfirm={() => vm.confirmFlag(f.id)} onDismiss={() => vm.dismissFlag(f)} />
              ))}
            </Stack>
          )}
        </CardContent></Card>
      </Box>

      {vm.resolveError && !vm.pendingDismiss && <Alert severity="error" sx={{ mt: 3 }}>{vm.resolveError}</Alert>}

      <Card sx={{ mt: 3 }}><CardContent>
        <Typography variant="h6" gutterBottom>History</Typography>
        {iv.excluded && (
          <Alert severity="error" sx={{ mb: 2 }}>
            Excluded from the dataset{iv.exclusion_reason ? `: ${iv.exclusion_reason}` : ''}
          </Alert>
        )}
        <AuditTimeline events={vm.history} emptyText="No review activity on this interview yet." />
      </CardContent></Card>

      <AuditReasonDialog
        open={!!vm.pendingDismiss}
        title="Dismiss a critical flag"
        description="Critical flags are strong fabrication or eligibility signals. Say why this one is not a problem, so the record stands up to audit."
        error={vm.resolveError}
        busy={vm.resolving}
        onCancel={vm.cancelDismiss}
        onSubmit={vm.submitDismiss} />
    </AppShell>
  );
}

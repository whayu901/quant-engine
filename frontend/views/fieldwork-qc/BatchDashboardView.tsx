'use client';

import {
  Alert, Box, Breadcrumbs, Button, Card, CardContent, CircularProgress, Link as MuiLink,
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow, ToggleButton,
  ToggleButtonGroup, Typography,
} from '@mui/material';
import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer,
  Tooltip as ReTooltip, XAxis, YAxis,
} from 'recharts';
import { ArrowBack, Block, CheckCircle, RateReview, ReportProblem, Tune } from '@mui/icons-material';
import { AppShell, PageLoader } from '@/components/layouts/AppShell';
import { StatCard } from '@/components/moleculs/StatCard';
import { AuditCard } from '@/components/moleculs/fieldwork/AuditCard';
import { QcSetupDialog } from '@/components/moleculs/fieldwork/QcSetupDialog';
import InterviewTable from '@/components/moleculs/fieldwork/InterviewTable';
import InterviewMap from '@/components/moleculs/fieldwork/LazyInterviewMap';
import { useBatchDashboard, type StatusFilter } from './logic/useBatchDashboard';

const FILTERS: StatusFilter[] = ['all', 'pass', 'flag', 'reject', 'review'];

export function BatchDashboardView() {
  const vm = useBatchDashboard();

  if (vm.isLoading) return <AppShell><PageLoader /></AppShell>;
  if (vm.failed || !vm.report) {
    return <AppShell><Alert severity="error">Failed to load this batch. Run QC first, then refresh.</Alert></AppShell>;
  }
  const r = vm.report;

  return (
    <AppShell>
      <Breadcrumbs sx={{ mb: 1 }}>
        <MuiLink component="button" underline="hover" color="inherit" onClick={vm.goToBatches}>Fieldwork QC</MuiLink>
        <Typography color="text.primary">{vm.batchName}</Typography>
      </Breadcrumbs>

      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4" sx={{ fontWeight: 700 }}>{vm.batchName}</Typography>
        <Box sx={{ display: 'flex', gap: 1 }}>
          <Button startIcon={<ArrowBack />} onClick={vm.goToBatches}>All batches</Button>
          <Button variant="outlined" startIcon={<Tune />} onClick={vm.qcSetup.start}
                  disabled={!vm.qcSetup.canOpen || vm.isRunning}>QC setup</Button>
        </Box>
      </Box>

      {vm.isRunning && (
        <Alert severity="info" sx={{ mb: 2 }}>QC is running. The numbers below update when it finishes.</Alert>
      )}
      {vm.runError && <Alert severity="error" sx={{ mb: 2 }}>QC did not finish: {vm.runError}</Alert>}
      {vm.checksNotRun.length > 0 && (
        <Alert severity="warning" sx={{ mb: 2 }}
               action={vm.checksNotRun.some((c) => c.needsSetup) ? (
                 <Button color="inherit" size="small" sx={{ whiteSpace: 'nowrap' }} onClick={vm.qcSetup.start}
                         disabled={!vm.qcSetup.canOpen || vm.isRunning}>Set up</Button>
               ) : undefined}>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>
            {vm.checksNotRun.length === 1 ? '1 check does' : `${vm.checksNotRun.length} checks do`} not run on this
            batch. Approved interviews were not tested for:
          </Typography>
          {vm.checksNotRun.map((c) => (
            <Typography key={c.label} variant="body2">{c.label}: {c.reason}</Typography>
          ))}
        </Alert>
      )}
      <QcSetupDialog vm={vm.qcSetup} />

      {/* Independent axes — NOT a partition (reject = fraud ∪ ineligible may overlap). */}
      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr', md: 'repeat(4,1fr)' }, gap: 2, mb: 1 }}>
        <StatCard title="Approved" value={r.approved} color="success" icon={<CheckCircle />} hint="qc_status = pass" />
        <StatCard title="Fraud rejected" value={r.fraud_rejected} color="error" icon={<ReportProblem />} hint="fabrication flag" />
        <StatCard title="Ineligible" value={r.ineligible} color="info" icon={<Block />} hint="screen-out, not fraud" />
        <StatCard title="Needs review" value={r.needs_review} color="warning" icon={<RateReview />} hint="warn-only" />
      </Box>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 3 }}>
        {r.interviews_total} interviews. Axes are independent signals (a record can be both fraud and ineligible) — not a 100% pie.
      </Typography>

      {vm.audit && (
        <AuditCard report={vm.audit} events={vm.auditEvents} downloading={vm.downloading}
                   error={vm.downloadError} onDownload={vm.downloadAudit} />
      )}

      <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' }, gap: 3, mb: 3 }}>
        <Card><CardContent>
          <Typography variant="h6" gutterBottom>Flags by check</Typography>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={vm.byCheck} margin={{ left: -10, bottom: 40 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="check" angle={-35} textAnchor="end" interval={0} height={70} tick={{ fontSize: 11 }} />
              <YAxis allowDecimals={false} />
              <ReTooltip />
              <Bar dataKey="count" fill="#0066FF" radius={[4, 4, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </CardContent></Card>

        <Card><CardContent>
          <Typography variant="h6" gutterBottom>Approved vs rejected over time</Typography>
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={r.trend} margin={{ left: -10 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="time" tick={{ fontSize: 11 }} tickFormatter={(t: string) => String(t).slice(11, 16) || String(t)} />
              <YAxis allowDecimals={false} />
              <ReTooltip />
              <Legend />
              <Line type="monotone" dataKey="approved" stroke="#10B981" strokeWidth={2} isAnimationActive={false} />
              <Line type="monotone" dataKey="rejected" stroke="#EF4444" strokeWidth={2} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </CardContent></Card>
      </Box>

      <Card sx={{ mb: 3 }}><CardContent>
        <Typography variant="h6" gutterBottom>Interviewer anomaly leaderboard</Typography>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>#</TableCell>
                <TableCell>Interviewer</TableCell>
                <TableCell align="right">Interviews</TableCell>
                <TableCell align="right">Avg duration (s)</TableCell>
                <TableCell align="right">Flag rate</TableCell>
                <TableCell align="right">Anomaly</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {vm.ranked.map((s, idx) => {
                const a = s.anomaly_score ?? 0;
                const bg = a >= 0.6 ? 'error.light' : a >= 0.3 ? 'warning.light' : undefined;
                return (
                  <TableRow key={s.id ?? s.interviewer_id} sx={{ backgroundColor: bg }}>
                    <TableCell>{idx + 1}</TableCell>
                    <TableCell sx={{ fontWeight: 600 }}>{s.interviewer_id}</TableCell>
                    <TableCell align="right">{s.n_interviews}</TableCell>
                    <TableCell align="right">{s.avg_duration_sec ?? '—'}</TableCell>
                    <TableCell align="right">{s.flag_rate != null ? `${Math.round(s.flag_rate * 100)}%` : '—'}</TableCell>
                    <TableCell align="right" sx={{ fontWeight: 700 }}>{a.toFixed(2)}</TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </TableContainer>
      </CardContent></Card>

      <Card sx={{ mb: 3 }}><CardContent>
        <Typography variant="h6" gutterBottom>Geographic distribution</Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mb: 1 }}>
          Pins coloured by QC status. {vm.bbox
            ? 'Blue rectangle = sampling area. Pins outside the box are out-of-area.'
            : 'No sampling area set for this batch.'}
        </Typography>
        {vm.mapPoints.length > 0
          ? <InterviewMap points={vm.mapPoints} bbox={vm.bbox} height={360} />
          : <Typography variant="body2" color="text.secondary">No GPS captured for this batch.</Typography>}
      </CardContent></Card>

      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 1 }}>
        <Typography variant="h6">Interviews</Typography>
        <ToggleButtonGroup size="small" exclusive value={vm.statusFilter}
                           onChange={(_e, v) => v && vm.setStatusFilter(v)}>
          {FILTERS.map((s) => (
            <ToggleButton key={s} value={s} sx={{ textTransform: 'capitalize' }}>{s}</ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Box>
      {vm.interviewsLoading
        ? <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}><CircularProgress /></Box>
        : <InterviewTable data={vm.interviews} onRowClick={(iv) => vm.openInterview(iv.id)} />}
    </AppShell>
  );
}

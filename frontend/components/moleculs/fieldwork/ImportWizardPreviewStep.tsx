'use client';

import {
  Alert, Chip, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow,
  TextField, Typography,
} from '@mui/material';
import type { useImportWizard } from '@/views/fieldwork-qc/logic/useImportWizard';

type Wizard = ReturnType<typeof useImportWizard>;

const fmt = (v: unknown) => (v === null || v === undefined || v === '' ? '—' : String(v));

/** Step 3: counts, row-level problems, first parsed rows, optional "save mapping as". */
export function ImportWizardPreviewStep({ vm }: { vm: Wizard }) {
  const p = vm.preview;
  if (!p) return null;
  const showSave = vm.profile === 'custom' || p.detected.level !== 'high';

  return (
    <Stack spacing={2}>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Chip label={`${p.counts.rows} rows`} />
        <Chip color="success" label={`${p.counts.importable} will be imported`} />
        {p.counts.skipped > 0 && <Chip color="warning" label={`${p.counts.skipped} skipped (no ID)`} />}
        {p.counts.with_problems > 0 && <Chip color="warning" variant="outlined"
          label={`${p.counts.with_problems} rows with problems`} />}
      </Stack>

      {p.problems_total > 0 && (
        <Alert severity="warning">
          <Typography variant="body2" sx={{ fontWeight: 600, mb: 0.5 }}>
            {p.problems_total} problem(s). The affected value is left empty; the row is still imported.
          </Typography>
          {p.problems.slice(0, 8).map((x, i) => (
            <Typography key={i} variant="caption" display="block">
              Row {x.row}{x.external_id ? ` (${x.external_id})` : ''} · {x.field}: {x.message}
            </Typography>
          ))}
          {p.problems_total > 8 && (
            <Typography variant="caption" display="block">…and {p.problems_total - 8} more</Typography>
          )}
        </Alert>
      )}

      <TableContainer sx={{ maxHeight: 280 }}>
        <Table size="small" stickyHeader>
          <TableHead>
            <TableRow>
              {['ID', 'Interviewer', 'Start', 'End', 'Duration (s)', 'GPS', 'Audio'].map((h) =>
                <TableCell key={h}>{h}</TableCell>)}
            </TableRow>
          </TableHead>
          <TableBody>
            {p.preview_rows.map((r, i) => (
              <TableRow key={i}>
                <TableCell>{fmt(r.external_id)}</TableCell>
                <TableCell>{fmt(r.interviewer_id)}</TableCell>
                <TableCell>{fmt(r.started_at)}</TableCell>
                <TableCell>{fmt(r.ended_at)}</TableCell>
                <TableCell>{fmt(r.duration_sec)}</TableCell>
                <TableCell>{r.gps_lat != null ? `${r.gps_lat}, ${r.gps_lng}` : '—'}</TableCell>
                <TableCell>{fmt(r.audio_ref)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>

      {showSave && (
        <TextField size="small" label="Save this mapping as… (optional)" value={vm.saveAs}
                   onChange={(e) => vm.setSaveAs(e.target.value)}
                   helperText="e.g. “k-oins v1”. The next export from the same tool is then recognised automatically." />
      )}
    </Stack>
  );
}

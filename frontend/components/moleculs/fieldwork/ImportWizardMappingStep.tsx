'use client';

import {
  Alert, Box, Chip, IconButton, MenuItem, Stack, Table, TableBody, TableCell, TableHead,
  TableRow, TextField, Tooltip, Typography,
} from '@mui/material';
import { DeleteOutline } from '@mui/icons-material';
import type { useImportWizard } from '@/views/fieldwork-qc/logic/useImportWizard';

type Wizard = ReturnType<typeof useImportWizard>;

const LEVEL_COLOR = { high: 'success', medium: 'warning', low: 'default' } as const;
const UNITS = ['auto', 'seconds', 'minutes', 'hms'];

/** Step 2: detected format banner + canonical field <-> source column table. */
export function ImportWizardMappingStep({ vm }: { vm: Wizard }) {
  const p = vm.preview;
  if (!p) return null;
  const detected = p.detected;
  const usedSaved = vm.profiles.find((x) => x.key === p.profile_used && !x.builtin);

  return (
    <Stack spacing={2}>
      <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
        <Typography variant="body2">Detected:</Typography>
        <Chip size="small" label={`${detected.label} (${detected.level} confidence)`}
              color={LEVEL_COLOR[detected.level]} />
        <Box sx={{ flex: 1 }} />
        <TextField select size="small" label="Mapping profile" sx={{ minWidth: 260 }}
                   value={vm.profile === 'custom' ? 'custom' : (vm.profile || '')}
                   onChange={(e) => vm.chooseProfile(e.target.value)}>
          <MenuItem value="">Auto-detect</MenuItem>
          {vm.profiles.map((x) => <MenuItem key={x.key} value={x.key}>{x.label}</MenuItem>)}
          {vm.profile === 'custom' && <MenuItem value="custom" disabled>Custom (edited)</MenuItem>}
        </TextField>
        {usedSaved?.id && (
          <Tooltip title="Delete this saved mapping">
            <IconButton size="small" onClick={() => vm.deleteSavedProfile(usedSaved.id!)}>
              <DeleteOutline fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
      </Stack>

      {detected.level === 'low' && !vm.profile && (
        <Alert severity="info">
          Format not recognised (a k-oins or other tool?). Pick the column for each field below, then
          save the mapping on the next step so the next export imports in one click.
        </Alert>
      )}
      {p.warnings.map((w) => <Alert key={w} severity="warning" sx={{ py: 0 }}>{w}</Alert>)}

      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell>Field</TableCell>
            <TableCell sx={{ width: 260 }}>Column in your file</TableCell>
            <TableCell>Sample values</TableCell>
            <TableCell sx={{ width: 170 }}>Format</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {vm.MAPPING_FIELDS.map((f) => {
            const r = p.resolved[f.key];
            const isDate = f.key === 'started_at' || f.key === 'ended_at';
            return (
              <TableRow key={f.key}>
                <TableCell>
                  {f.label}{f.required && <Typography component="span" color="error"> *</Typography>}
                </TableCell>
                <TableCell>
                  <TextField select size="small" fullWidth value={r?.column ?? ''}
                             error={f.required && !r}
                             onChange={(e) => vm.editField(f.key, { column: e.target.value })}>
                    <MenuItem value=""><em>not mapped</em></MenuItem>
                    {p.headers.map((h) => <MenuItem key={h} value={h}>{h}</MenuItem>)}
                  </TextField>
                  {r?.date_column && (
                    <Typography variant="caption" color="text.secondary">+ date from “{r.date_column}”</Typography>
                  )}
                </TableCell>
                <TableCell sx={{ color: 'text.secondary', fontSize: 12, maxWidth: 260,
                                 overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {vm.sampleFor(f.key) || '—'}
                </TableCell>
                <TableCell>
                  {isDate && r && (
                    <Tooltip title={f.hint ?? ''}>
                      <TextField key={`${f.key}-${r.format}`} size="small" placeholder="auto" defaultValue={r.format && r.format !== 'auto' ? r.format : ''}
                                 onBlur={(e) => { if ((e.target.value || null) !== (r.format && r.format !== 'auto' ? r.format : null)) vm.editField(f.key, { format: e.target.value || 'auto' }); }} />
                    </Tooltip>
                  )}
                  {f.key === 'duration_sec' && r && (
                    <TextField select size="small" value={r.unit ?? 'auto'}
                               onChange={(e) => vm.editField(f.key, { unit: e.target.value })}>
                      {UNITS.map((u) => <MenuItem key={u} value={u}>{u}</MenuItem>)}
                    </TextField>
                  )}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>

      <Typography variant="caption" color="text.secondary">
        {p.answer_columns.length} survey answer column(s) will be kept
        {p.unmapped_columns.length > 0 && `; ignored system columns: ${p.unmapped_columns.join(', ')}`}.
      </Typography>
    </Stack>
  );
}

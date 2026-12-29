'use client';

import {
  Alert, Autocomplete, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle,
  Stack, TextField, Typography,
} from '@mui/material';
import type { useQcSetup } from '@/views/fieldwork-qc/logic/useQcSetup';
import type { GpsBbox } from '@/types/fieldwork';

type Setup = ReturnType<typeof useQcSetup>;

const AREA_FIELDS: Array<{ key: keyof GpsBbox; label: string }> = [
  { key: 'lat_min', label: 'Latitude from' },
  { key: 'lat_max', label: 'Latitude to' },
  { key: 'lng_min', label: 'Longitude from' },
  { key: 'lng_max', label: 'Longitude to' },
];

function QuestionPicker({ label, help, options, value, suggested, onChange }: {
  label: string;
  help: string;
  options: string[];
  value: string[];
  suggested: string[];
  onChange: (v: string[]) => void;
}) {
  const canSuggest = suggested.length > 0 && suggested.join('|') !== value.join('|');
  return (
    <Box>
      <Autocomplete multiple disableCloseOnSelect size="small" options={options} value={value}
                    onChange={(_e, v) => onChange(v)}
                    renderTags={(v, getTagProps) => v.map((o, k) => {
                      const { key, ...rest } = getTagProps({ index: k });
                      return <Chip key={key} size="small" label={o} {...rest} />;
                    })}
                    renderInput={(p) => <TextField {...p} label={label} helperText={help} />} />
      {canSuggest && (
        <Button size="small" sx={{ mt: 0.5 }} onClick={() => onChange(suggested)}>
          Use suggestion ({suggested.length} questions: {suggested[0]} … {suggested[suggested.length - 1]})
        </Button>
      )}
    </Box>
  );
}

/** Per-batch QC rules: every study has its own length, questions, quota and area. */
export function QcSetupDialog({ vm }: { vm: Setup }) {
  const { form, setup } = vm;
  if (!form || !setup) return null;

  const keys = setup.questions.map((q) => q.key);
  const screening = setup.questions.find((q) => q.key === form.question);
  const range = setup.gps_range;
  const median = setup.median_duration_sec;

  return (
    <Dialog open={vm.open} onClose={vm.isSaving ? undefined : vm.close} fullWidth maxWidth="md">
      <DialogTitle>QC setup</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
          Leave a field empty to switch that check off. The audit report lists every check that did not run.
        </Typography>
        {setup.reviewed_flags > 0 && (
          <Alert severity="warning" sx={{ mb: 2 }}>
            Flags already reviewed in this batch: {setup.reviewed_flags}. Running QC again reopens them; the
            earlier decisions stay in the event log.
          </Alert>
        )}

        <Stack spacing={3} sx={{ mt: 1 }}>
          <Box>
            <Typography variant="subtitle2" gutterBottom>Interview length (minutes)</Typography>
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: 'repeat(3, 1fr)' }, gap: 2 }}>
              <TextField size="small" label="Shortest plausible" value={form.minMinutes}
                         onChange={(e) => vm.patch({ minMinutes: e.target.value })} />
              <TextField size="small" label="Longest plausible" value={form.maxMinutes}
                         onChange={(e) => vm.patch({ maxMinutes: e.target.value })} />
              <TextField size="small" label="Shortest gap between interviews" value={form.gapMinutes}
                         onChange={(e) => vm.patch({ gapMinutes: e.target.value })} />
            </Box>
            {median != null && (
              <Typography variant="caption" color="text.secondary">
                Half of the interviews in this batch are shorter than {(median / 60).toFixed(1)} minutes.
              </Typography>
            )}
          </Box>

          <QuestionPicker label="Rating questions" options={keys} value={form.ratingBlock}
                          suggested={setup.suggested_rating_block}
                          help="Flags an interview that gives the same score to all of them. At least 3."
                          onChange={(v) => vm.patch({ ratingBlock: v })} />

          <QuestionPicker label="Questions to compare between interviews" options={keys}
                          value={form.duplicateBlock} suggested={setup.suggested_duplicate_block}
                          help="Flags one interviewer's interviews when all of these answers are identical. This is a critical fraud flag, so choose many questions (at least 5) and leave out names and phone numbers."
                          onChange={(v) => vm.patch({ duplicateBlock: v })} />

          <Box>
            <Typography variant="subtitle2" gutterBottom>Who qualifies</Typography>
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' }, gap: 2 }}>
              <Autocomplete size="small" options={keys} value={form.question}
                            onChange={(_e, v) => vm.patch({ question: v, allowed: [] })}
                            renderInput={(p) => <TextField {...p} label="Screening question" />} />
              <Autocomplete multiple freeSolo clearOnBlur disableCloseOnSelect size="small" disabled={!form.question}
                            options={screening?.choices ?? []} value={form.allowed}
                            onChange={(_e, v) => vm.patch({ allowed: v.map((x) => x.trim()).filter(Boolean) })}
                            renderTags={(v, getTagProps) => v.map((o, k) => {
                              const { key, ...rest } = getTagProps({ index: k });
                              return <Chip key={key} size="small" label={o} {...rest} />;
                            })}
                            renderInput={(p) => (
                              // Text typed without Enter must count: dropping it would reject valid respondents.
                              <TextField {...p} label="Allowed answers" onBlur={(e) => {
                                const typed = e.target.value.trim();
                                if (typed && !form.allowed.includes(typed)) vm.patch({ allowed: [...form.allowed, typed] });
                              }} />
                            )} />
            </Box>
          </Box>

          <Box>
            <Typography variant="subtitle2" gutterBottom>Sampling area (decimal degrees)</Typography>
            <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr 1fr', sm: 'repeat(4, 1fr)' }, gap: 2 }}>
              {AREA_FIELDS.map(({ key, label }) => (
                <TextField key={key} size="small" label={label} value={form.area[key]}
                           onChange={(e) => vm.patch({ area: { ...form.area, [key]: e.target.value } })} />
              ))}
            </Box>
            <Typography variant="caption" color="text.secondary">
              {range
                ? `Interviews in this batch run from ${range.lat_min.toFixed(3)} to ${range.lat_max.toFixed(3)} latitude and ${range.lng_min.toFixed(3)} to ${range.lng_max.toFixed(3)} longitude. Enter the area from the sampling plan, not this range.`
                : 'No GPS in this batch.'}
            </Typography>
          </Box>

          <TextField size="small" label="Reason for the change (kept in the audit trail)" value={form.reason}
                     onChange={(e) => vm.patch({ reason: e.target.value })} />
        </Stack>
      </DialogContent>
      {vm.error && <Alert severity="error" sx={{ mx: 3, mt: 1 }}>{vm.error}</Alert>}
      <DialogActions>
        <Button onClick={vm.close} disabled={vm.isSaving}>Cancel</Button>
        <Button variant="contained" onClick={vm.submit} disabled={vm.isSaving}>
          {vm.isSaving ? 'Saving…' : 'Save & run QC'}
        </Button>
      </DialogActions>
    </Dialog>
  );
}

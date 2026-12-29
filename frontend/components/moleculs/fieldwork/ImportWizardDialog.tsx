'use client';

import {
  Alert, Box, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle,
  Step, StepLabel, Stepper, Typography,
} from '@mui/material';
import { UploadFile } from '@mui/icons-material';
import type { useImportWizard } from '@/views/fieldwork-qc/logic/useImportWizard';
import { ImportWizardMappingStep } from './ImportWizardMappingStep';
import { ImportWizardPreviewStep } from './ImportWizardPreviewStep';

type Wizard = ReturnType<typeof useImportWizard>;

const STEPS = ['File', 'Map columns', 'Preview & import'];

/** CAPI import wizard: upload -> detected format + mapping -> preview + problems -> import (then QC runs). */
export function ImportWizardDialog({ vm }: { vm: Wizard }) {
  const { step } = vm;
  const summary = (vm.result?.result_summary ?? {}) as { imported?: number; skipped?: number; problems_total?: number };

  return (
    <Dialog open={vm.open} onClose={vm.close} fullWidth maxWidth="md">
      <DialogTitle>Import fielding data</DialogTitle>
      <DialogContent>
        <Stepper activeStep={Math.min(step, 2)} sx={{ mb: 3, mt: 1 }}>
          {STEPS.map((s) => <Step key={s} completed={step === 3 || STEPS.indexOf(s) < step}><StepLabel>{s}</StepLabel></Step>)}
        </Stepper>

        {vm.error && <Alert severity="error" sx={{ mb: 2 }}>{vm.error}</Alert>}

        {step === 0 && (
          <Box sx={{ textAlign: 'center', py: 4 }}>
            <Button component="label" variant="outlined" size="large" startIcon={<UploadFile />}>
              Choose CSV / XLSX export
              <input type="file" hidden accept=".csv,.xlsx,.xlsm"
                     onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) vm.chooseFile(f); }} />
            </Button>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
              SurveyToGo, k-oins or any CAPI export. The format is detected automatically; you can adjust the column mapping.
            </Typography>
            {vm.file && (
              <Typography variant="body2" sx={{ mt: 2 }}>
                {vm.file.name} {vm.isPreviewing && <CircularProgress size={14} sx={{ ml: 1 }} />}
              </Typography>
            )}
            {vm.preview && vm.isDemoCsv && (
              <Alert severity="success" sx={{ mt: 2, textAlign: 'left' }}>
                Detected: {vm.preview.detected.label} (high confidence), {vm.preview.counts.importable} interviews.
              </Alert>
            )}
          </Box>
        )}
        {step === 1 && <ImportWizardMappingStep vm={vm} />}
        {step === 2 && <ImportWizardPreviewStep vm={vm} />}
        {step === 3 && (
          <Alert severity="success">
            Imported {summary.imported ?? 0} interviews
            {summary.skipped ? `, skipped ${summary.skipped}` : ''}
            {summary.problems_total ? `, ${summary.problems_total} field problem(s) noted` : ''}.
            The QC detectors are running now. Open the batch to see which checks still need setting up.
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={vm.close}>{step === 3 ? 'Close' : 'Cancel'}</Button>
        {step === 0 && vm.preview && vm.isDemoCsv && (
          <Button variant="contained" onClick={vm.doImport} disabled={!vm.canImport}>Import &amp; run QC</Button>
        )}
        {step === 0 && vm.preview && (
          <Button variant={vm.isDemoCsv ? 'outlined' : 'contained'} onClick={() => vm.setStep(1)}>
            {vm.isDemoCsv ? 'Review mapping' : 'Next'}
          </Button>
        )}
        {step === 1 && <Button onClick={() => vm.setStep(0)}>Back</Button>}
        {step === 1 && (
          <Button variant="contained" onClick={() => vm.setStep(2)}
                  disabled={!vm.preview || !vm.preview.resolved.external_id || vm.isPreviewing}>Next</Button>
        )}
        {step === 2 && <Button onClick={() => vm.setStep(1)}>Back</Button>}
        {step === 2 && (
          <Button variant="contained" onClick={vm.doImport} disabled={!vm.canImport}>
            {vm.isImporting ? 'Importing…' : 'Import & run QC'}
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
}

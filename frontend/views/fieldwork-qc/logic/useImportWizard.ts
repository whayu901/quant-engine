'use client';

import { useCallback, useState } from 'react';
import {
  useDeleteImportProfile, useImportBatch, useImportProfiles, useImportWithMapping,
  usePreviewImport, useRunBatch,
} from '@/store/queries/fieldwork';
import type {
  ImportFieldKey, ImportFieldSpec, ImportMapping, ImportPreview, ImportResult,
} from '@/types/fieldwork';

export type WizardStep = 0 | 1 | 2 | 3;   // file -> mapping -> preview -> done

/** Fields the mapping table lets the user pick a column for. */
export const MAPPING_FIELDS: Array<{ key: ImportFieldKey; label: string; required?: boolean; hint?: string }> = [
  { key: 'external_id', label: 'Interview / subject ID', required: true },
  { key: 'interviewer_id', label: 'Interviewer / surveyor' },
  { key: 'respondent_ref', label: 'Respondent reference' },
  { key: 'started_at', label: 'Start time', hint: 'Format: auto (dd/MM/yyyy, ISO, epoch) or e.g. dd/MM/yyyy HH:mm:ss' },
  { key: 'ended_at', label: 'End time' },
  { key: 'duration_sec', label: 'Duration', hint: 'Blank = derived from start/end' },
  { key: 'gps_lat', label: 'GPS latitude' },
  { key: 'gps_lng', label: 'GPS longitude' },
  { key: 'gps_combined', label: 'GPS (lat,lng in one column)' },
  { key: 'audio_ref', label: 'Audio file' },
];

function errMessage(e: unknown): string {
  const err = e as { response?: { data?: { message?: string; detail?: unknown } }; message?: string };
  const d = err?.response?.data;
  if (d?.message) return d.message;
  if (typeof d?.detail === 'string') return d.detail;
  return err?.message || 'Something went wrong.';
}

/** All state + handlers for the CAPI import wizard (components are presentational). */
export function useImportWizard() {
  const previewM = usePreviewImport();
  const importM = useImportWithMapping();
  const legacyImportM = useImportBatch();
  const runBatch = useRunBatch();
  const deleteProfileM = useDeleteImportProfile();

  const [open, setOpen] = useState(false);
  const [batchId, setBatchId] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [step, setStep] = useState<WizardStep>(0);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [profile, setProfile] = useState<string>('');          // '' = auto-detected
  const [saveAs, setSaveAs] = useState('');
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const profilesQuery = useImportProfiles(open);

  const reset = () => {
    setFile(null); setStep(0); setPreview(null); setProfile(''); setSaveAs('');
    setResult(null); setError(null);
  };

  const start = (id: string) => { reset(); setBatchId(id); setOpen(true); };
  const close = () => { setOpen(false); reset(); };

  const runPreview = useCallback((f: File, opts: { profile?: string; mapping?: ImportMapping } = {}) => {
    setError(null);
    previewM.mutate({ file: f, ...opts }, {
      onSuccess: (p) => { setPreview(p); if (opts.mapping) setProfile('custom'); },
      onError: (e) => setError(errMessage(e)),
    });
  }, [previewM]);

  const chooseFile = (f: File) => {
    setFile(f); setPreview(null); setProfile('');
    runPreview(f);
  };

  /** Pick another built-in/saved profile (re-previews with it). */
  const chooseProfile = (key: string) => {
    setProfile(key);
    if (file) runPreview(file, key ? { profile: key } : {});
  };

  const editField = (field: ImportFieldKey, patch: Partial<ImportFieldSpec> & { column?: string }) => {
    if (!preview || !file) return;
    const mapping: ImportMapping = JSON.parse(JSON.stringify(preview.mapping));
    const spec: ImportFieldSpec = mapping.fields[field] ?? { columns: [] };
    if ('column' in patch) spec.columns = patch.column ? [patch.column] : [];
    if ('format' in patch) spec.format = patch.format || null;
    if ('unit' in patch) spec.unit = patch.unit || null;
    mapping.fields[field] = spec;
    runPreview(file, { mapping });
  };

  const sampleFor = (field: ImportFieldKey): string => {
    const col = preview?.resolved[field]?.column;
    const vals = col ? preview?.sample_values[col] ?? [] : [];
    return vals.map(String).join('  |  ');
  };

  const canImport = !!preview && !!preview.resolved.external_id && preview.counts.importable > 0
    && !importM.isPending && !previewM.isPending;

  const afterImport = (r: ImportResult) => {
    setResult(r);
    if (r.status === 'completed' && batchId) {
      runBatch.mutate(batchId);
      setStep(3);
    } else {
      setError(r.error || 'Import failed.');
    }
  };

  /** Import with the mapping on screen (custom edits, chosen or detected profile), then run QC. */
  const doImport = () => {
    if (!file || !batchId || !preview) return;
    setError(null);
    const custom = profile === 'custom';
    importM.mutate({
      batchId, file,
      profile: custom ? undefined : (profile || preview.profile_used),
      mapping: custom ? preview.mapping : undefined,
      saveAs: saveAs.trim() || undefined,
    }, { onSuccess: afterImport, onError: (e) => setError(errMessage(e)) });
  };

  /** One click for a confidently-detected demo CSV: the original import endpoint, then run QC. */
  const quickImport = () => {
    if (!file || !batchId) return;
    setError(null);
    legacyImportM.mutate({ batchId, file }, {
      onSuccess: (r) => afterImport(r as ImportResult),
      onError: (e) => setError(errMessage(e)),
    });
  };

  const isDemoCsv = preview?.detected.name === 'qual_engine_csv' && preview.detected.level === 'high'
    && !profile && /\.csv$/i.test(file?.name ?? '');

  const deleteSavedProfile = (id: string) => {
    deleteProfileM.mutate(id, { onSuccess: () => { if (profile === `saved:${id}`) chooseProfile(''); } });
  };

  return {
    open, batchId, file, step, setStep, preview, profile, saveAs, setSaveAs, result, error,
    profiles: profilesQuery.data ?? [],
    isPreviewing: previewM.isPending,
    isImporting: importM.isPending || legacyImportM.isPending,
    canImport, isDemoCsv,
    MAPPING_FIELDS,
    start, close, chooseFile, chooseProfile, editField, sampleFor, doImport, quickImport,
    deleteSavedProfile,
  };
}

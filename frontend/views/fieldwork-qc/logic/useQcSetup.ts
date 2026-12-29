'use client';

import { useState } from 'react';
import { useBatch, useBatchSetup, useSaveRulesAndRun } from '@/store/queries/fieldwork';
import { errorText } from '@/helpers/fieldwork/errorText';
import type { BatchSetup, GpsBbox, QcRules } from '@/types/fieldwork';

export interface QcSetupForm {
  minMinutes: string;
  maxMinutes: string;
  gapMinutes: string;
  ratingBlock: string[];
  duplicateBlock: string[];
  question: string | null;
  allowed: string[];
  area: Record<keyof GpsBbox, string>;
  reason: string;
}

const EMPTY_AREA: QcSetupForm['area'] = { lat_min: '', lat_max: '', lng_min: '', lng_max: '' };

/** 90 -> "1.5"; unset -> "". */
function toMinutes(seconds: number | null | undefined): string {
  return seconds == null ? '' : String(Math.round((seconds / 60) * 100) / 100);
}

/** "" -> null. Accepts a decimal comma. Throws a readable error for anything else. */
function parseNumber(text: string, label: string): number | null {
  const t = text.trim().replace(',', '.');
  if (!t) return null;
  const n = Number(t);
  if (!Number.isFinite(n)) throw new Error(`${label} must be a number.`);
  return n;
}

function parseMinutes(text: string, label: string): number | null {
  const n = parseNumber(text, label);
  return n == null ? null : Math.round(n * 60);
}

function toForm(rules: QcRules): QcSetupForm {
  const quota = rules.eligibility;
  const box = rules.gps_bbox;
  return {
    minMinutes: toMinutes(rules.speeder_below),
    maxMinutes: toMinutes(rules.too_long_above),
    gapMinutes: toMinutes(rules.cadence_min_gap_sec),
    ratingBlock: rules.straightlining_block ?? [],
    duplicateBlock: rules.duplicate_block ?? [],
    question: quota?.question ?? (quota?.q1_age_in ? 'q1_age' : null),
    allowed: (quota?.allowed ?? quota?.q1_age_in ?? []).map(String),
    area: box
      ? { lat_min: String(box.lat_min), lat_max: String(box.lat_max),
          lng_min: String(box.lng_min), lng_max: String(box.lng_max) }
      : EMPTY_AREA,
    reason: '',
  };
}

/** Form -> rules. Keeps rules this screen does not show; null = switched off. */
function toRules(form: QcSetupForm, saved: QcRules): QcRules {
  const area = {
    lat_min: parseNumber(form.area.lat_min, 'Latitude'),
    lat_max: parseNumber(form.area.lat_max, 'Latitude'),
    lng_min: parseNumber(form.area.lng_min, 'Longitude'),
    lng_max: parseNumber(form.area.lng_max, 'Longitude'),
  };
  const corners = Object.values(area).filter((v) => v != null).length;
  if (corners > 0 && corners < 4) throw new Error('Fill in all four sampling-area coordinates, or leave them all empty.');
  if (form.question && form.allowed.length === 0) throw new Error('Choose at least one allowed answer for the screening question.');

  const rules: QcRules = {
    ...saved,
    speeder_below: parseMinutes(form.minMinutes, 'Minimum duration'),
    too_long_above: parseMinutes(form.maxMinutes, 'Maximum duration'),
    straightlining_block: form.ratingBlock.length ? form.ratingBlock : null,
    duplicate_block: form.duplicateBlock.length ? form.duplicateBlock : null,
    eligibility: form.question ? { question: form.question, allowed: form.allowed } : null,
    gps_bbox: corners === 4 ? (area as GpsBbox) : null,
  };
  const gap = parseMinutes(form.gapMinutes, 'Minimum gap');
  if (gap == null) delete rules.cadence_min_gap_sec;   // back to the default
  else rules.cadence_min_gap_sec = gap;
  return rules;
}

/** State + handlers for the QC setup dialog of one batch. */
export function useQcSetup(batchId: string) {
  const batch = useBatch(batchId);
  const setup = useBatchSetup(batchId);
  const save = useSaveRulesAndRun(batchId);
  const [form, setForm] = useState<QcSetupForm | null>(null);   // null = closed
  const [error, setError] = useState<string | null>(null);

  const data: BatchSetup | undefined = setup.data;

  return {
    open: form !== null,
    form,
    error,
    setup: data,
    isSaving: save.isPending,
    canOpen: !!data && data.interviews > 0,
    start: () => { if (data) { setError(null); setForm(toForm(data.rules)); } },
    close: () => setForm(null),
    patch: (p: Partial<QcSetupForm>) => setForm((f) => (f ? { ...f, ...p } : f)),
    submit: () => {
      if (!form) return;
      setError(null);
      let rules: QcRules;
      try {
        rules = toRules(form, batch.data?.rules ?? {});
      } catch (e) {
        setError((e as Error).message);
        return;
      }
      save.mutate({ rules, reason: form.reason.trim() || undefined }, {
        onSuccess: () => setForm(null),
        onError: (e) => setError(errorText(e)),
      });
    },
  };
}

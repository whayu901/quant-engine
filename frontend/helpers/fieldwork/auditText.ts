// Plain-language text for audit events (shared by the batch Audit card and the
// interview History timeline).

import type { QCReviewEvent } from '@/types/fieldwork';
import { checkLabel } from '@/helpers/fieldwork/flagText';

export function formatWhen(iso?: string | null, unknown?: boolean): string {
  if (!iso) return unknown ? 'time not recorded' : '—';
  // Backend timestamps are naive UTC.
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);
  return d.toLocaleString(undefined, { day: '2-digit', month: 'short', year: 'numeric',
                                       hour: '2-digit', minute: '2-digit' });
}

export function describeEvent(e: QCReviewEvent): string {
  const flag = e.check ? checkLabel(e.check) : 'flag';
  switch (e.action) {
    case 'confirmed': return `Confirmed ${flag}`;
    case 'dismissed': return `Dismissed ${flag}`;
    case 'reopened': return `Reopened ${flag}`;
    case 'note': return e.check ? `Note on ${flag}` : 'Added a note';
    case 'interview_excluded': return 'Excluded interview from the dataset';
    case 'interview_reinstated': return 'Reinstated interview';
    case 'rules_changed': return 'Changed QC rules';
    case 'qc_run': {
      const m = (e.meta ?? {}) as Record<string, unknown>;
      return `QC run: ${m.interviews ?? '?'} interviews, ${m.flags_total ?? '?'} flags`;
    }
    default: return e.action;
  }
}

export function statusShift(e: QCReviewEvent): string | null {
  if (!e.qc_status_before || !e.qc_status_after || e.qc_status_before === e.qc_status_after) return null;
  return `${e.qc_status_before} → ${e.qc_status_after}`;
}

// Human-readable labels + one-line explanations for Fieldwork QC flags.
// The backend stores raw evidence in `flag.detail` (see backend/app/fieldwork_qc.py);
// this turns it into a sentence a non-technical reviewer can act on.

type Detail = Record<string, unknown> | null | undefined;

export const CHECK_LABEL: Record<string, string> = {
  speeder: 'Speeder',
  too_long: 'Implausibly long',
  straightlining: 'Straightlining',
  gps_out_of_area: 'GPS outside sampling area',
  gps_identical: 'Identical GPS',
  duplicate_openend: 'Duplicate answers',
  audio_presence: 'No audio',
  cadence_impossible: 'Impossible cadence',
  eligibility: 'Ineligible respondent',
  audio_mismatch: 'Audio vs answers mismatch',
};

export function checkLabel(check: string): string {
  return CHECK_LABEL[check] ?? check.replace(/_/g, ' ');
}

function num(v: unknown): string {
  return typeof v === 'number' ? String(Math.round(v * 100) / 100) : String(v ?? '?');
}

function others(d: NonNullable<Detail>, self?: string | null): string {
  const shared = Array.isArray(d.shared_with) ? (d.shared_with as string[]) : [];
  const rest = shared.filter((x) => x !== self);
  if (rest.length === 0) return '';
  const shown = rest.slice(0, 4).join(', ');
  return rest.length > 4 ? ` (${shown} +${rest.length - 4} more)` : ` (${shown})`;
}

export function describeFlag(check: string, detail: Detail, selfRef?: string | null): string {
  const d = detail ?? {};
  switch (check) {
    case 'speeder':
      return `Interview took ${num(d.duration_sec)}s, below the ${num(d.threshold)}s minimum. Too fast to have actually been administered.`;
    case 'too_long':
      return `Interview took ${num(d.duration_sec)}s, above the ${num(d.threshold)}s maximum. Possibly left open or filled in later.`;
    case 'straightlining':
      return `Every item in the rating block was answered "${String(d.value)}" (${Array.isArray(d.block) ? d.block.length : '?'} items in a row).`;
    case 'gps_out_of_area':
      return `GPS ${num(d.lat)}, ${num(d.lng)} is outside the sampling area for this study.`;
    case 'gps_identical':
      return `Same GPS point (${num(d.lat)}, ${num(d.lng)}) recorded on ${num(d.count)} interviews by ${String(d.interviewer_id ?? 'one interviewer')}${others(d, selfRef)}. Respondents were likely not visited in person.`;
    case 'duplicate_openend':
      return `Identical answer pattern on ${num(d.count)} interviews by ${String(d.interviewer_id ?? 'one interviewer')}${others(d, selfRef)}. Strong sign of copy-paste fabrication.`;
    case 'audio_presence':
      return 'No audio recording was captured, so the interview cannot be verified.';
    case 'cadence_impossible':
      return d.reason === 'overlap'
        ? `Overlaps in time with ${String(d.with)} by the same interviewer. One person cannot run both.`
        : `Only ${num(d.gap_sec)}s between this interview and ${String(d.with)} (minimum ${num(d.min_gap_sec)}s). Not enough time to reach the next respondent.`;
    case 'eligibility': {
      const allowed = Array.isArray(d.allowed) ? (d.allowed as unknown[]).join(', ') : 'allowed answers';
      // Flags written before QC setup existed carry q1_age instead of question/value.
      const answer = d.question ? `${String(d.question)} = "${String(d.value)}"` : `Age band "${String(d.q1_age)}"`;
      return `${answer} is outside the quota (${allowed}). Screen-out, not fraud.`;
    }
    case 'audio_mismatch':
      return 'The audio recording does not match the answers recorded in the questionnaire.';
    default:
      return '';
  }
}

// q1, q2, ... q10 instead of q1, q10, q2.
export function naturalCompare(a: string, b: string): number {
  return a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
}

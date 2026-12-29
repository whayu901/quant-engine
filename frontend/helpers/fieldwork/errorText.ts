/** Backend errors arrive as {detail: string | {message}}. */
export function errorText(err: unknown): string {
  const d = (err as { response?: { data?: { detail?: unknown } } }).response?.data?.detail;
  if (typeof d === 'string') return d;
  if (d && typeof d === 'object' && 'message' in d) return String((d as { message: unknown }).message);
  return (err as Error).message || 'Something went wrong.';
}

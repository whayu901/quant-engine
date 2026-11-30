// The Next.js middleware (middleware.ts) gates protected routes on the `qe_token`
// cookie, while the API client reads the token from localStorage. Keep the cookie
// in sync with localStorage so a successful login actually gets past the middleware.

const COOKIE_NAME = 'qe_token';
const MAX_AGE_SEC = 60 * 60 * 24 * 7; // 7 days

export function setAuthCookie(token: string): void {
  if (typeof document === 'undefined') return;
  document.cookie = `${COOKIE_NAME}=${encodeURIComponent(token)}; Path=/; Max-Age=${MAX_AGE_SEC}; SameSite=Lax`;
}

export function clearAuthCookie(): void {
  if (typeof document === 'undefined') return;
  document.cookie = `${COOKIE_NAME}=; Path=/; Max-Age=0; SameSite=Lax`;
}

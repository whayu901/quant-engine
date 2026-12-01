---
tags: [reference, setup, integrations]
---
# Integrations & secrets setup

Where every credential goes, and what to create for Phase 1b (Google Meet / Zoom import).

## Rule: secrets only in `.env`

| File | Tracked in git? | Put real keys here? |
|---|---|---|
| `.env` (repo root) | **no** (git-ignored) | **yes** — Docker Compose reads it (`env_file: .env`) |
| `.env.example` | **yes** | **never** — placeholders only, it is published with the repo |
| `frontend/.env.local` | no | only `NEXT_PUBLIC_*` values (they are shipped to the browser — no secrets) |

If a real key ever lands in a tracked file: don't commit it; move it to `.env`; and if it was
committed or pushed, **revoke it** in the provider's console (deleting the commit is not enough).

## AI keys (Phase 1, available now)

One switch picks the LLM behind the analysis grid, content analysis and project chat:
`LLM_PROVIDER=gemini | anthropic`. No key for the chosen provider → **extractive** (no-AI) mode,
clearly labelled in the UI. Current plan (2026-12-01): **Gemini while we iterate**, then back to
**Claude `claude-sonnet-5`** once the flows are right.

```bash
# .env — Gemini (testing)
LLM_PROVIDER=gemini
GEMINI_API_KEY=...                     # aistudio.google.com → Get API key
GEMINI_MODEL=gemini-2.5-flash

# .env — Claude (target)
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-api03-...     # console.anthropic.com → API Keys. Real API keys start with sk-ant-api03-
ANALYSIS_MODEL=claude-sonnet-5         # analysis grid + content analysis
ANALYSIS_EFFORT=high                   # low | medium | high | xhigh | max
CHAT_MODEL=claude-sonnet-5             # project chat
CHAT_EFFORT=medium                     # chat is interactive: lighter effort

# Transcription
TRANSCRIPTION_PROVIDER=deepgram
DEEPGRAM_API_KEY=...                   # console.deepgram.com
DEEPGRAM_MODEL=nova-2                  # supports Bahasa Indonesia
DEFAULT_LANGUAGE=id
```

**Gemini free tier = dummy data only.** On the free tier Google may use prompts and responses to
improve its products, so never run real Kadence/client interviews through it; the UI shows a
reminder whenever results come from Gemini. Free-tier rate limits are low: analysis retries a 429
twice (15 s backoff), chat does not retry and shows "Gemini rate limit reached".

The Anthropic account needs **credits** (Console → Plans & Billing); a valid key on an empty
account fails with "credit balance is too low", shown in the UI as "no credits left".

Then `docker compose up -d --force-recreate backend worker` (they re-read `.env` on creation). A
rejected key shows "The Gemini/Anthropic API key was rejected" on the grid instead of results.

## Phase 1b — Google Meet (import recordings after the call)

What to create (Google Cloud console, one project for the app):
1. **Enable APIs:** Google Meet REST API, Google Drive API.
2. **OAuth consent screen:** *Internal* if everyone is in one Google Workspace (e.g. Kadence's),
   otherwise *External* in testing mode with the researchers added as test users.
3. **Scopes:** `https://www.googleapis.com/auth/meetings.space.readonly` (find conference
   records + recordings/transcripts) and `https://www.googleapis.com/auth/drive.readonly`
   (download the recording file Meet saves to the host's Drive).
4. **OAuth client** → type *Web application* → authorised redirect URI
   `http://localhost:8000/integrations/google/callback` (add the production URL later).

```bash
# .env
GOOGLE_CLIENT_ID=...apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=http://localhost:8000/integrations/google/callback
```

Requirements on the meeting side: the host's Workspace edition must allow **recording**
(Business Standard or higher), and the meeting has to be recorded by the host. Meet's own
transcript (if turned on) can be imported too, as a second option to our Deepgram transcript.

## Phase 1b — Zoom (Cloud Recording API)

Zoom App Marketplace → **Develop → Build App**:
- **General app (user-managed OAuth)** when each researcher connects their own Zoom account, or
- **Server-to-Server OAuth** when Kadence's Zoom admin connects the whole account once.
- Scope: cloud recording read (`cloud_recording:read:list_user_recordings` and the
  recording-file read scope in Zoom's granular scopes).
- Redirect URL (user-managed OAuth only): `http://localhost:8000/integrations/zoom/callback`.

```bash
# .env
ZOOM_CLIENT_ID=...
ZOOM_CLIENT_SECRET=...
ZOOM_ACCOUNT_ID=...            # Server-to-Server OAuth only
ZOOM_REDIRECT_URI=http://localhost:8000/integrations/zoom/callback
```

Requirement: the Zoom plan must have **cloud recording** (Pro or higher), and meetings must be
recorded to the cloud (not "local recording").

Also set `FRONTEND_URL` (default `http://localhost:3000`) — the OAuth callback redirects back to
`{FRONTEND_URL}/settings`. Google additionally requests `openid email` so the connected account
can be shown by email. Only user-managed Zoom OAuth is implemented (`ZOOM_ACCOUNT_ID` /
Server-to-Server is not read yet). After setting the variables:
`docker compose up -d --force-recreate backend worker`, then Settings → Connections → Connect.

> Exact scope names and console menus change over time — confirm them in the provider's console.

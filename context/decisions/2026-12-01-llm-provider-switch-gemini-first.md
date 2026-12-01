---
tags: [decision]
date: 2026-12-01
---

# LLM provider switch: Gemini while iterating, Claude Sonnet 5 as target

**Decision.** Analysis grid, content analysis and project chat run behind one provider switch
(`LLM_PROVIDER=gemini | anthropic`, `app/core/llm_providers.py`). We use **Gemini
(`gemini-2.5-flash`, free tier)** to get the flows working, then switch back to **Claude
`claude-sonnet-5`** once the output is what we want.

**Why.** The Anthropic account has no credits yet, and the user does not want to run models
locally. Gemini's free tier lets us exercise the real LLM path now. Keeping both behind one
interface means the switch back is a `.env` change, not code.

**Constraints.**
- Gemini free tier: Google may use prompts to improve its products → **dummy data only**, never
  real client interviews (UI shows a reminder).
- Free-tier rate limits are low; analysis retries 429s, chat fails fast with a readable message.
- Quotes stay verbatim from transcripts whichever provider runs; models only pick turn ids.

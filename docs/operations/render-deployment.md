# Running the pilot on Render (paid setup, superseded)

**The pilot now uses the free setup in `free-hosting-setup.md` (Render free web service and Supabase).** This page describes the earlier paid layout, which `render.yaml` no longer matches. Kept for reference.

Status: **written, not deployed.** Render has not validated `render.yaml`. The start script was run once
on a Windows laptop with SQLite; it migrated, ran the worker and served `/health` and `/app/`.

## What it creates

| Piece | Plan | Price seen on render.com/pricing, 2026-12-12 |
|---|---|---|
| Web service (app and operations worker in one container) | `0.5c-512mb` | US$7 a month |
| PostgreSQL | `0.1c-256mb` | US$6 a month |
| Disk, 1 GB (encrypted uploads, deletion record) | | US$0.25 a month |

About US$13.25 a month on the free Hobby workspace, before bandwidth and database storage above what the plan includes.
Region is Singapore: Render has no region in India, so data leaves India. The privacy notice must say so.
The older service in the README (`onrender.com`) runs the old backend and is separate from this.

## Steps (owner)

1. Merge the release branch first; Render builds from a branch on GitHub.
2. Run `python deployment/make_pilot_env.py render.env` locally. Keep the file private.
3. In Render: New, then Blueprint, pick the repository.
4. When asked, enter:
   * `STORAGE_KEYS_JSON`: the value from `render.env`, **without** the surrounding single quotes. Keep a copy:
     losing it makes stored files unreadable.
   * `SIGNUP_ALLOWED_EMAILS`: invited addresses, separated by commas.
   * Already set in `render.yaml`: `PILOT_SIGNUP_CLOSES_AFTER=2027-03-31` (new sign-ups are refused after that date, India time; change the date to move it), `STATEMENT_IMPORT_ENABLED=true` (CSV or text only, 1 MB and 5,000 rows at most, source files deleted after `SOURCE_RETENTION_DAYS=30`). The app refuses to start with import on unless private storage keys are set and retention is 30 days or less.
   * `CORS_ORIGINS` and `FRONTEND_URL`: the service's own address, such as `https://advisor-pilot.onrender.com`.
5. Model providers (all optional; with none set the app gives fixed built-in answers). Add keys as env vars in the Render dashboard; each provider is used only when its key is set, in this order: Groq (`GROQ_API_KEY`, `GROQ_API_KEY_1` to `_4`), Google Gemini (`GOOGLE_API_KEY_1` to `_4`), then OpenRouter (`OPENROUTER_API_KEY`, `_1` to `_3`), Cerebras (`CEREBRAS_API_KEY`, `_1` to `_3`), Mistral (`MISTRAL_API_KEY`, `_1` to `_3`), SambaNova (`SAMBANOVA_API_KEY`, `_1` to `_3`) NVIDIA NIM (`NVIDIA_API_KEY`, `_1` to `_3`), Cloudflare Workers AI (`CLOUDFLARE_ACCOUNT_ID` plus `CLOUDFLARE_API_TOKEN`, `_1` to `_3`), Cohere (`COHERE_API_KEY`, `_1` to `_3`), Hugging Face (`HF_TOKEN`, `_1` to `_3`), Z.ai (`ZAI_API_KEY`, `_1` to `_3`) and ModelScope (`MODELSCOPE_API_KEY`, `_1` to `_3`). Optional model-id overrides: `GROQ_MODELS`, `GEMINI_MODEL`, `OPENROUTER_MODELS`, `CEREBRAS_MODELS`, `MISTRAL_MODELS`, `SAMBANOVA_MODELS`, `NVIDIA_MODELS`, `CLOUDFLARE_MODELS`, `COHERE_MODELS`, `HUGGINGFACE_MODELS`, `ZAI_MODELS`, `MODELSCOPE_MODELS` (comma-separated); endpoints can be overridden with `<NAME>_BASE_URL` (`OPENROUTER_BASE_URL`, `CEREBRAS_BASE_URL`, `MISTRAL_BASE_URL`, `SAMBANOVA_BASE_URL`, `NVIDIA_BASE_URL`, `CLOUDFLARE_BASE_URL`, `COHERE_BASE_URL`, `HUGGINGFACE_BASE_URL`, `ZAI_BASE_URL`, `MODELSCOPE_BASE_URL`). Default model ids were not checked against the live providers; if one is retired the app skips it and moves on, and the override fixes it without a code change. Each provider you enable is another third party that may receive user text when the user allows the AI model; Settings and the privacy page list the configured ones automatically.
6. Deploy from the dashboard. Auto-deploy is off.
7. Check `/health`, sign up with an invited address, and confirm an uninvited one is refused.

## Check on the first deploy

* **Disk permission.** The container runs as user 10001. If start-up fails creating `/data/private`, the disk
  is not writable by that user.
* **Sign-in limits.** The app ignores proxy headers, so behind Render all visitors may share one address
  and one limit. Fine for a few testers; revisit before more.
* **Backups.** The notice promises backups last no longer than 30 days. The Hobby workspace lists a 3-day
  point-in-time recovery window. Check that nothing keeps copies longer, including disk snapshots.
* **Restore drill.** Not done.

## Not available in this setup

Statement upload, monthly reports and tax drafts stay off in production. Email is off, so password reset
does not work: the support contact has to help.

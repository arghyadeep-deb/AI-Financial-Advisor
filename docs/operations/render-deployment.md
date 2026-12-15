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
5. Deploy from the dashboard. Auto-deploy is off.
6. Check `/health`, sign up with an invited address, and confirm an uninvited one is refused.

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

# Free hosting setup: Render free web service + Supabase free database

Status: **written, not deployed.** No Supabase or Render account was created. `render.yaml` has not been validated by Render.
Cost: US$0. This replaces the paid setup in `render-deployment.md`.

## Know these limits first

| Limit | What it means for the pilot |
|---|---|
| Supabase free projects **pause after 1 week of inactivity** | If nobody uses the app for a week, the database stops (the keep-awake workflow in step 7 prevents this). Open the Supabase dashboard and press Restore. Use the app weekly during the pilot to avoid it. |
| Supabase free has **no automatic backups** | If the project is lost, the data is lost. Nothing is kept longer than 30 days, which suits the notice. If you take a manual dump, delete it within 30 days. |
| Render free **sleeps after 15 minutes idle** | The first visit after a quiet spell takes about 1 minute to wake (a cold start). Tell testers to wait. |
| Render free has **no disk** | Uploaded statement files and the deletion record sit in `/tmp` and vanish on every restart or wake-up. Statements already imported stay in the database; only the stored original file is lost (it would have been deleted after 30 days anyway). A re-process of an old upload will say the source is unavailable. A deletion that was half done at a restart is not resumed. |
| Retention runs inside the app | Cleanup (30-day source files, export expiry, deletions, notices) runs at start-up and then every minute while the app is awake (`OPERATIONS_IN_PROCESS=true`). Nothing runs while it sleeps, and it catches up on wake. No worker is needed. |
| Render free allows about 750 running hours a month | Enough for one service. |

Keep `STORAGE_KEYS_JSON` safe even though files are temporary: the app will not start without it.

## Step by step

### 1. Create the Supabase project (you do this)
1. Go to supabase.com, sign in, and choose **New project** on the free plan.
2. Pick a strong database password and save it in a password manager.
3. Region: **Southeast Asia (Singapore)**, to match Render's Singapore region.
4. Wait until the project is ready.

### 2. Copy the connection string
1. In the project, press **Connect** at the top.
2. Choose **Session pooler** (port 5432). Render's free tier only has IPv4, and the direct connection is IPv6 only, so do not use the direct string.
3. Copy the URI. It looks like `postgresql://postgres.<project>:[YOUR-PASSWORD]@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres`.
4. Replace `[YOUR-PASSWORD]` with your password. If the password has symbols such as `@`, `/` or `#`, either avoid them or percent-encode them.
5. The app accepts `postgres://` and `postgresql://` and rewrites them. SSL is switched on by `DATABASE_SSLMODE=require` in `render.yaml`.

The transaction pooler (port 6543) also works: the app turns prepared statements off for it automatically.
Migrations are safest on the session pooler, so prefer it.

### 3. Keys
Nothing to make by hand on Render. `render.yaml` has Render generate `SECRET_KEY` and `STORAGE_KEY_SEED`; the
storage key `k1` is derived from the seed. Do not change or delete `STORAGE_KEY_SEED` afterwards, or stored files
become unreadable. (Hosts that take a hand-made key can still use `python deployment/make_pilot_env.py render.env`
and set `STORAGE_KEYS_JSON`, which wins over the seed.)

### 4. Put the code on a branch Render can build
Render builds from GitHub. Decide whether to merge `halo-complete` into `main` or point Render at `halo-complete`.
This was not merged or deployed.

### 5. Create the service on Render
1. In Render, choose **New**, then **Blueprint**, and pick the repository and branch.
2. Confirm it shows one **free** web service and no database.
3. Enter the values it asks for:
   * `DATABASE_URL`: the Supabase string from step 2.
   * `SIGNUP_ALLOWED_EMAILS`: invited addresses, separated by commas.
   * `CORS_ORIGINS` and `FRONTEND_URL` are not needed: they default to `RENDER_EXTERNAL_URL`, which Render sets to the
     service address. Set them only for a custom domain.
4. Already set in `render.yaml`: SSL required, 3 database connections, import on (CSV or text, 1 MB, 5,000 rows), 30-day retention, sign-ups close after 31 March 2027, invite-only.

### 6. Deploy and check
1. Press **Deploy** (auto-deploy is off). The first start runs the database migrations, so it takes a few minutes.
2. Open `/health`. It should answer ok.
3. Sign up with an invited address. Try an uninvited address; it should be refused.
4. In the logs, look for "operations run inside the web process".
5. Upload a small CSV and check the monthly report.

### 7. Keep Supabase awake (free)
The workflow `.github/workflows/keep-awake.yml` calls `/health/db` on the app every 3 days. That endpoint runs `SELECT 1` and returns
only `{"status":"ok"}`, so no user data is involved, and it also wakes the Render service.
1. On GitHub: repository **Settings > Secrets and variables > Actions > Variables > New repository variable**.
2. Name `APP_URL`, value the Render address, for example `https://advisor-pilot.onrender.com` (no trailing path).
3. Test it once: **Actions > keep-awake > Run workflow**. A green run with "HTTP 200" means it works.
4. Until `APP_URL` is set, the job does nothing and succeeds.
5. **GitHub turns off scheduled workflows after 60 days with no repository activity.** A commit, or pressing Enable on the workflow in the Actions tab, turns it back on. Check it in the Actions tab now and then. Note the Supabase 1-week pause is the real deadline, so a stopped workflow can still let the project pause.

### If something fails
* "SSL" or "connection refused" errors: use the Session pooler string, not the direct one.
* "prepared statement ... does not exist": you are on port 6543 with an old setting; keep `DATABASE_DISABLE_PREPARED_STATEMENTS=true`.
* "password authentication failed": the password in `DATABASE_URL` is wrong or not percent-encoded.
* Database unreachable after a quiet week: restore the paused Supabase project.

## Not changed
The Docker compose pilot (`docker-compose.pilot.yml`) still has its own Postgres and its own `operations` service. In-process
operations stay off there.

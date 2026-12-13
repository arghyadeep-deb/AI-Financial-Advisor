# Turn on password-reset email (Render)

Forgot password is built and tested, but no email is sent until you switch it on. Until then the
Forgot password page still answers with the same message for every address, tells people that email
reset is not switched on yet, and shows the support address (`SUPPORT_EMAIL`).

Sending uses [Resend](https://resend.com). On Render's free plan there is no separate worker: the web
app sends the reset email itself, straight after the request, and again from its in-process loop every
`OPERATIONS_TICK_SECONDS` (60 by default) for anything still waiting. That loop only sends mail when
`MAIL_LIVE_ENABLED=true`; with it off, nothing is sent.

## Before you start (in Resend, done by you)

1. Create a Resend account and **verify a sending domain** you own (Resend > Domains > Add domain).
   Add the DNS records Resend shows (SPF/DKIM, and a DMARC record) at your domain's DNS provider and
   wait until Resend shows the domain as **Verified**. A subdomain such as `mail.yourdomain.in` is best.
   Without a verified domain Resend refuses to send to anyone but your own Resend login address.
2. Create an API key (Resend > API Keys) with **Sending access** only, ideally limited to that domain.
   Copy it once. This key is yours: only you add it, only in the Render dashboard. Never put it in
   the code, in `render.yaml`, in `.env.example`, in a chat or in a ticket.

## The Render environment settings

Render > your service (`advisor-pilot`) > Environment. Set all of these **in one save**: the app refuses
to start if `MAIL_LIVE_ENABLED=true` is set while the key, the sender or the app address is missing
(Render then keeps the previous version running and the deploy shows as failed).

| Name | Example value | Notes |
| --- | --- | --- |
| `MAIL_PROVIDER` | `resend` | Must be exactly `resend`. |
| `MAIL_LIVE_ENABLED` | `true` | The on/off switch. Set back to `false` to stop all sending. |
| `RESEND_API_KEY` | *(your own Resend API key)* | **Secret. Only you add this**, pasted straight into Render. Nothing in this repository contains it. |
| `MAIL_FROM` | `advisor@mail.yourdomain.in` | A plain address only (no name, no `<...>`), on the domain you verified in Resend. |
| `PUBLIC_APP_URL` | `https://advisor-pilot.onrender.com` | The address people open the app at, starting with `https://`, no trailing path. The reset link in the email is built from this (`https://.../#/reset?token=...`), never from the incoming request. If left empty it falls back to `FRONTEND_URL`, then to Render's own `RENDER_EXTERNAL_URL`. |

Optional, only if you want something other than the default:

| Name | Default | Notes |
| --- | --- | --- |
| `MAIL_DAILY_LIMIT` | `100` | Most emails the app sends per day (UTC), 0 to 100. Resend's free plan allows 100 a day; lower it if other apps share the Resend account. |
| `PASSWORD_RESET_MINUTES` | `30` | How long a reset link works. Each link works once. |
| `SUPPORT_EMAIL` | the support address from the privacy notice | Shown on the Forgot password page only while email reset is off. |

Leave these as they already are (they are in `render.yaml`): `OPERATIONS_IN_PROCESS=true` (runs the mail
loop inside the web app), `SUPPRESSION_JOURNAL`, `PRIVATE_STORAGE_ROOT`, `STORAGE_ACTIVE_KEY` and
`STORAGE_KEY_SEED` (queued emails are stored encrypted with this key; do not change it).
`NOTIFICATION_EMAIL_ENABLED` stays `false`: this turns on reset email only, not other notices.

Note: `render.yaml` keeps `MAIL_LIVE_ENABLED` at `"false"`. If you ever re-sync the Blueprint, check that
value again afterwards.

## Check that it worked

1. After the deploy finishes, open `https://<your app address>/auth/password-reset/status`.
   It should show `"email_enabled": true`. (`false` means one of the settings above is missing or
   `MAIL_PROVIDER` is not `resend`.)
2. Open the app's Log in page. The line "Password reset by email is not switched on yet" should be gone.
3. Choose **Forgot password?**, enter the email of an account you own, and send. Within a minute an
   email "Reset your Advisor password" should arrive from your `MAIL_FROM` address (check spam too).
4. Open the link. It should open `https://<your app address>/#/reset` with the form ready. Choose a new
   password, save, and log in with it. Any other device or tab you were signed in on is signed out.
5. In Resend > Emails the message shows as **Delivered**. In Render > Logs you should see
   `mail delivery accepted`. The logs never contain addresses or reset links.

If no email arrives:

- `mail delivery attempt failed` in the logs: Resend refused it. Usually the domain is not verified
  yet, `MAIL_FROM` is not on the verified domain, or the key is wrong or revoked. The app tries that email
  up to 3 times over about 15 minutes, then gives up on it; ask for a new link after fixing the cause.
- `mail delivery requires operator review` or `mail delivery configuration unavailable` in the logs:
  a setting is unusable (for example `MAIL_FROM` with a name in it). Fix it and ask for a new link.
- Nothing in the logs: check step 1. With `email_enabled` false no email is created at all.
- Asking again too often for the same address is quietly limited (5 per 15 minutes) and always gets the
  same answer on screen, so wait 15 minutes before testing again.
- The per-IP limit (`AUTH_IP_RESET_LIMIT`, 30 per 15 minutes) counts the address the app sees. On Render
  that is Render's proxy, so for now the limit is shared by everyone using the app.

## Turn it off again

Set `MAIL_LIVE_ENABLED=false` and save. Sending stops at once; the Forgot password page goes back to
saying email reset is not switched on. You can also revoke the key in Resend.

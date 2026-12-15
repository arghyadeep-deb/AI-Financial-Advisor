import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, session } from "../lib";
import { Banner, Button, Field, TextInput } from "../ui";
import "./auth.css";

type Msg = { kind: "bad" | "warn" | "info" | "ok"; text: string } | null;
/** What the server says about reset email. The same answer for everyone; it says nothing about any account. */
export type ResetStatus = { email_enabled: boolean; support_email: string | null; expires_minutes: number };

/** Hand-over between the login page and these pages, kept in memory only (never in the address or storage). */
export const resetHandoff: { email: string; done: boolean } = { email: "", done: false };

let statusCache: Promise<ResetStatus | null> | null = null;
/** Whether reset email is switched on. Asked once per page load; null if the server could not say. */
export function resetStatus(): Promise<ResetStatus | null> {
  if (!statusCache) {
    statusCache = api("/auth/password-reset/status", { auth: false }).then((r) =>
      r.ok && r.data && typeof r.data.email_enabled === "boolean" ? (r.data as ResetStatus) : null);
    statusCache.then((s) => { if (!s) statusCache = null; });
  }
  return statusCache;
}

const GENERIC_SENT = "If an account exists for that email, we have sent it a link to reset the password. Check your inbox and spam folder.";
const MIN_LENGTH = 10;

/** A mailto link to support with the account's email filled in. Nothing is sent until the person sends it themselves. */
export function supportMailto(support: string, email: string): string {
  const subject = "Advisor password reset";
  const body = `Hi,\n\nPlease help me reset the password for my Advisor account: ${email}\n\nI am writing from the email address I signed up with.\n`;
  return `mailto:${support}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}

function SupportLine({ status }: { status: ResetStatus | null }) {
  if (!status || status.email_enabled) return null;
  return (
    <Banner kind="warn" lead="Email reset is not switched on yet.">
      No email will arrive for now.
      {status.support_email ? <> To reset your password, write to <a href={"mailto:" + status.support_email}>{status.support_email}</a> from the email address you signed up with.</> : null}
    </Banner>
  );
}

export function ForgotPassword() {
  const [email, setEmail] = useState(resetHandoff.email);
  const [error, setError] = useState<string | undefined>();
  const [msg, setMsg] = useState<Msg>(null);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [status, setStatus] = useState<ResetStatus | null>(null);
  const ref = useRef<HTMLInputElement>(null);

  useEffect(() => { let live = true; resetStatus().then((s) => { if (live) setStatus(s); }); return () => { live = false; }; }, []);
  /** True only when the server has said reset email is off. While it has not answered, the page reads as before. */
  const emailOff = status !== null && !status.email_enabled;
  const support = status?.support_email ?? null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const value = email.trim();
    if (!value) { setError("Enter your email."); setMsg(null); requestAnimationFrame(() => ref.current?.focus()); return; }
    setError(undefined);
    setMsg(null);
    if (emailOff) {
      // Email reset is off: send nothing to the server, which could not email anyone. Open a ready-made message to support instead.
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value)) { setError("Enter a valid email address, like name@example.com."); requestAnimationFrame(() => ref.current?.focus()); return; }
      resetHandoff.email = value;
      if (!support) {
        setMsg({ kind: "warn", text: "Email reset is not switched on yet and no support address is set, so a reset cannot be asked for here. Ask the person who invited you to Advisor." });
        return;
      }
      setSent(true);
      location.href = supportMailto(support, value);
      setMsg({ kind: "info", text: `Your email app should open with a message to ${support}. Send it from ${value}, the address you signed up with. If nothing opened, write to ${support} yourself.` });
      return;
    }
    setBusy(true);
    const r = await api("/auth/password-reset/request", { method: "POST", body: { email: value }, auth: false });
    setBusy(false);
    if (r.ok) {
      resetHandoff.email = value;
      setSent(true);
      const minutes = status?.expires_minutes;
      setMsg({ kind: "info", text: GENERIC_SENT + (minutes ? ` The link works once, for ${minutes} minutes.` : "") });
      return;
    }
    if (r.status === 422) { setError("Enter a valid email address, like name@example.com."); requestAnimationFrame(() => ref.current?.focus()); return; }
    setMsg({ kind: "bad", text: r.error ?? "Request failed. Try again." });
  }

  return (
    <div className="au">
      <div className="au-grid">
        <div className="au-main">
          <h1>Forgot your password?</h1>
          <p className="au-sub">{emailOff
            ? (support
              ? "Enter the email you signed up with. Email reset is not switched on yet, so this opens a ready-made message to support, who will help you get back in."
              : "Email reset is not switched on yet, so no reset link can be sent for now.")
            : "Enter the email you signed up with. We will send a link to choose a new password."}</p>
          <div className="au-msg"><SupportLine status={status} /></div>
          <div className="au-msg" aria-live="polite">{msg ? <Banner kind={msg.kind}>{msg.text}</Banner> : null}</div>
          <form noValidate onSubmit={submit} className="au-form">
            <Field label="Email" id="reset_email" error={error}>
              <TextInput ref={ref} name="email" type="email" autoComplete="email" required value={email}
                onChange={(e) => { setEmail(e.target.value); if (sent) setSent(false); }} />
            </Field>
            <Button variant="primary" block type="submit" loading={busy} loadingLabel="Sending">{emailOff ? (sent ? "Open the message again" : "Email support to reset") : (sent ? "Send again" : "Send reset link")}</Button>
          </form>
          <div className="au-links">
            <a href="#/login">Back to log in</a>
            <a href="#/reset">Have a reset code?</a>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Reads the token from #/reset?token=... (the part after # never reaches the server). */
function tokenFromAddress(): string {
  const token = new URLSearchParams(location.hash.split("?")[1] ?? "").get("token") ?? "";
  return /^[A-Za-z0-9_-]{10,200}$/.test(token) ? token : "";
}

type ResetErrors = Partial<Record<"code" | "password" | "confirm", string>>;

export function ResetPassword() {
  const [fromLink] = useState(tokenFromAddress);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [errors, setErrors] = useState<ResetErrors>({});
  const [msg, setMsg] = useState<Msg>(null);
  const [busy, setBusy] = useState(false);
  const [badLink, setBadLink] = useState(false);
  const refs = { code: useRef<HTMLInputElement>(null), password: useRef<HTMLInputElement>(null), confirm: useRef<HTMLInputElement>(null) };

  // Take the token out of the address bar and the history once it has been read.
  useEffect(() => {
    if (location.hash.includes("?")) history.replaceState(null, "", location.pathname + location.search + "#/reset");
  }, []);

  function show(errs: ResetErrors, banner?: Msg) {
    setErrors(errs);
    setMsg(banner ?? (Object.keys(errs).length ? { kind: "bad", text: "Some fields need a change. They are marked below." } : null));
    const first = (["code", "password", "confirm"] as const).find((n) => errs[n]);
    if (first) requestAnimationFrame(() => refs[first].current?.focus());
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const token = fromLink || code.trim();
    const local: ResetErrors = {};
    if (!fromLink && !token) local.code = "Enter the reset code from the email.";
    else if (!fromLink && !/^[A-Za-z0-9_-]{10,200}$/.test(token)) local.code = "This code does not look right. Copy it from the email again.";
    if (!password) local.password = "Choose a new password.";
    else if (password.length < MIN_LENGTH) local.password = `Use at least ${MIN_LENGTH} characters.`;
    if (password && confirm !== password) local.confirm = "The two passwords do not match.";
    if (Object.keys(local).length) { show(local); return; }

    setBusy(true);
    show({});
    setBadLink(false);
    const r = await api("/auth/password-reset/confirm", { method: "POST", body: { token, new_password: password }, auth: false });
    setBusy(false);
    if (r.ok) {
      setPassword("");
      setConfirm("");
      resetHandoff.done = true;
      // Every session of this account has ended on the server. Drop this tab's copy too, then go to log in.
      if (session.active) session.clear();
      location.hash = "#/login";
      return;
    }
    if (r.status === 400) {
      setBadLink(true);
      show({}, { kind: "bad", text: (fromLink ? "This reset link" : "This reset code") + " is not valid any more. It may have been used already, or it has expired. Ask for a new one." });
      return;
    }
    if (r.status === 422) { show({ password: r.error ?? "Choose a different password." }); return; }
    show({}, { kind: "bad", text: r.error ?? "Request failed. Try again." });
  }

  return (
    <div className="au">
      <div className="au-grid">
        <div className="au-main">
          <h1>Choose a new password</h1>
          <p className="au-sub">{fromLink ? "Your reset link is ready. Pick a new password for your account." : "Enter the reset code from the email and pick a new password."} Changing it signs you out on every device.</p>
          <div className="au-msg" aria-live="polite">
            {msg ? <Banner kind={msg.kind} action={badLink ? <a href="#/forgot">Get a new link</a> : undefined}>{msg.text}</Banner> : null}
          </div>
          <form noValidate onSubmit={submit} className="au-form">
            {fromLink ? null : (
              <Field label="Reset code" id="reset_code" error={errors.code} hint="It is in the reset email, under the link.">
                <TextInput ref={refs.code} name="reset_code" autoComplete="one-time-code" spellCheck={false} required maxLength={200} value={code} onChange={(e) => setCode(e.target.value)} />
              </Field>
            )}
            <Field label="New password" id="new_password" error={errors.password}
              hint="Use a long, unique password. 12 or more characters is a good start; the minimum is 10.">
              <div className="au-pw">
                <TextInput ref={refs.password} name="new_password" type={showPw ? "text" : "password"} autoComplete="new-password" required maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)} />
                <button type="button" className="au-pw-toggle" aria-pressed={showPw} onClick={() => setShowPw((v) => !v)}>{showPw ? "Hide password" : "Show password"}</button>
              </div>
            </Field>
            <Field label="Type the new password again" id="confirm_password" error={errors.confirm}>
              <TextInput ref={refs.confirm} name="confirm_password" type={showPw ? "text" : "password"} autoComplete="new-password" required maxLength={128} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
            </Field>
            <Button variant="primary" block type="submit" loading={busy} loadingLabel="Saving">Save new password</Button>
          </form>
          <div className="au-links">
            <a href="#/login">Back to log in</a>
            <a href="#/forgot">Need a new link?</a>
          </div>
        </div>
      </div>
    </div>
  );
}

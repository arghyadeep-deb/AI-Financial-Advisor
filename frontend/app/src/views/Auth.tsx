import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, session, state } from "../lib";
import { Banner, Button, Checkbox, Field, Ledger, TextInput } from "../ui";
import { LANDING_SCENARIO as sample, money } from "./landing/storyScenario";
import { resetHandoff, resetStatus } from "./PasswordReset";
import "./auth.css";

type Name = "full_name" | "email" | "password";
type Errors = Partial<Record<Name, string>>;
type Msg = { kind: "bad" | "warn" | "info" | "ok"; text: string } | null;

const ORDER: Name[] = ["full_name", "email", "password"];
const FIELD_NAMES: Name[] = ["full_name", "email", "password"];

/** Plain-language text for what the API says about one field. Falls back to the API's own sentence. */
function friendly(field: Name, message: string, type?: string): string {
  const m = message.toLowerCase();
  if (field === "email") {
    if (m.includes("reserved") || m.includes("special-use")) return "This email domain can't be used. Check the part after the @, or use a real address.";
    if (m.includes("@") || m.includes("email")) return "Enter a valid email address, like name@example.com.";
  }
  if (field === "full_name") {
    if (type === "string_too_short" || m.includes("at least")) return "Enter your name (at least 2 characters).";
    if (type === "string_too_long" || m.includes("at most")) return "Use 100 characters or fewer.";
  }
  if (field === "password" && (type === "string_too_long" || m.includes("at most"))) return "Use 128 characters or fewer.";
  return message.replace(/^value error,\s*/i, "").replace(/^./, (c) => c.toUpperCase());
}

/** Map the API's field errors (and, for older shapes, FastAPI's `loc`) to our fields. */
function fieldErrors(data: any): Errors {
  const out: Errors = {};
  const list: { field: string; message: string; type?: string }[] = [];
  if (Array.isArray(data?.field_errors)) list.push(...data.field_errors);
  const d = data?.detail;
  if (Array.isArray(d)) for (const e of d) list.push({ field: Array.isArray(e.loc) ? String(e.loc[e.loc.length - 1]) : "", message: String(e.msg ?? "Invalid"), type: e.type });
  for (const e of list) {
    const f = FIELD_NAMES.find((n) => n === e.field);
    if (f && !out[f]) out[f] = friendly(f, e.message, e.type);
  }
  return out;
}

export function Auth({ mode }: { mode: "login" | "signup" }) {
  const signup = mode === "signup";
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  // Arriving from a finished password reset: say so once, then forget it.
  const [msg, setMsg] = useState<Msg>(() => signup || !resetHandoff.done ? null
    : { kind: "ok", text: "Password changed. You were signed out everywhere. Log in with your new password." });
  const [email, setEmail] = useState(signup ? "" : resetHandoff.email);
  const [resetOff, setResetOff] = useState(false);
  const [busy, setBusy] = useState(false);
  const [showPw, setShowPw] = useState(false);
  const [adult, setAdult] = useState(false);
  const [adultErr, setAdultErr] = useState<string | null>(null);
  const adultRef = useRef<HTMLInputElement>(null);
  const refs = {
    full_name: useRef<HTMLInputElement>(null),
    email: useRef<HTMLInputElement>(null),
    password: useRef<HTMLInputElement>(null),
  };

  function show(errs: Errors, banner?: Msg) {
    setErrors(errs);
    setMsg(banner ?? (Object.keys(errs).length ? { kind: "bad", text: "Some fields need a change. They are marked below." } : null));
    const first = ORDER.find((n) => errs[n]);
    if (first) requestAnimationFrame(() => refs[first].current?.focus());
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const local: Errors = {};
    if (signup && name.trim().length < 2) local.full_name = "Enter your name (at least 2 characters).";
    if (!email.trim()) local.email = "Enter your email.";
    if (!password) local.password = signup ? "Choose a password." : "Enter your password.";
    // Pilot rule: a self-declaration only, never checked. It is sent and recorded server-side as unverified.
    if (signup && !adult) { setAdultErr("Tick the box to confirm you are 18 or older."); if (!Object.keys(local).length) { show({}); requestAnimationFrame(() => adultRef.current?.focus()); return; } }
    if (Object.keys(local).length) { show(local); return; }

    setBusy(true);
    setMsg(null);
    setErrors({});
    const body: Record<string, string | boolean> = { email: email.trim(), password };
    if (signup) { body.full_name = name.trim(); body.adult_confirmed = true; }
    const r = await api(signup ? "/auth/signup" : "/auth/login", { method: "POST", body, auth: false });
    setBusy(false);
    if (!r.ok) {
      const errs = fieldErrors(r.data);
      if (Object.keys(errs).length) { show(errs); return; }
      // A password-policy message arrives without a field: put it on the password field and keep the sentence.
      if ((r.status === 400 || r.status === 422) && /password/i.test(r.error ?? "")) { show({ password: r.error ?? "Choose a different password." }); return; }
      show({}, { kind: "bad", text: r.error ?? "Request failed." });
      return;
    }
    session.set(r.data.access_token);
    state.user = { id: r.data.user_id, name: r.data.full_name, email: r.data.email };
    setPassword("");
    location.hash = signup ? "#/profile" : "#/dashboard";
  }

  // The server says whether reset email is switched on (the same answer for everyone).
  useEffect(() => {
    if (signup) return;
    resetHandoff.done = false;
    let live = true;
    resetStatus().then((s) => { if (live && s) setResetOff(!s.email_enabled); });
    return () => { live = false; };
  }, [signup]);

  /** Forgot password: open the request page, carrying the email typed here (in memory, not in the address). */
  function reset() {
    resetHandoff.email = email.trim();
    location.hash = "#/forgot";
  }

  return (
    <div className="au">
      <div className="au-grid">
        <div className="au-main">
          <h1>{signup ? "Create your account" : "Welcome back"}</h1>
          <p className="au-sub">{signup ? "Free, invite-only pilot until March 2027. An educational tool, not financial advice." : "Log in to see your numbers."}</p>
          {signup ? <Banner kind="warn" lead="Test pilot: use fictional figures only.">Approved privacy and service terms are not published yet; read the pilot drafts: <a href="#/privacy">Privacy Policy</a> and <a href="#/terms">Terms of Service</a>. Do not enter real financial or identity information.</Banner> : null}
          {!signup ? <p className="set-card-note"><a href="#/privacy">Privacy Policy</a> · <a href="#/terms">Terms of Service</a> (pilot drafts)</p> : null}
          <div className="au-msg" aria-live="polite">{msg ? <Banner kind={msg.kind}>{msg.text}</Banner> : null}</div>
          <form noValidate onSubmit={submit} className="au-form">
            {signup ? (
              <Field label="Full name" id="full_name" error={errors.full_name}>
                <TextInput ref={refs.full_name} name="full_name" autoComplete="name" required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
              </Field>
            ) : null}
            <Field label="Email" id="email" error={errors.email}>
              <TextInput ref={refs.email} name="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Password" id="password" error={errors.password}
              hint={signup ? "Use a long, unique password. 12 or more characters is a good start; the minimum is 10." : undefined}>
              <div className="au-pw">
                <TextInput ref={refs.password} name="password" type={showPw ? "text" : "password"} autoComplete={signup ? "new-password" : "current-password"} required maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)} />
                <button type="button" className="au-pw-toggle" aria-pressed={showPw} onClick={() => setShowPw((v) => !v)}>{showPw ? "Hide password" : "Show password"}</button>
              </div>
            </Field>
            {signup ? (
              <div>
                <Checkbox ref={adultRef} id="adult_confirm" required label="I confirm I am 18 or older" checked={adult}
                  hint="We record this as your own statement, with the date. We do not check it."
                  onChange={(e) => { setAdult(e.target.checked); if (e.target.checked) setAdultErr(null); }} />
                <div className="ui-error" aria-live="polite">{adultErr ? <span>{adultErr}</span> : null}</div>
              </div>
            ) : null}
            <Button variant="primary" block type="submit" loading={busy} loadingLabel={signup ? "Creating account" : "Logging in"}>{signup ? "Create account" : "Log in"}</Button>
          </form>
          <div className="au-links">
            {signup ? <a href="#/login">Already have an account? Log in</a> : <a href="#/signup">New here? Create an account</a>}
            {signup ? null : <Button variant="ghost" size="sm" onClick={reset}>Forgot password?</Button>}
          </div>
          {!signup && resetOff ? <p className="au-side-note">Password reset by email is not switched on yet. Choose Forgot password? to see how to get help.</p> : null}
        </div>

        <aside className="au-side" aria-labelledby="au-side-h">
          <h2 id="au-side-h">Your numbers, checked by rules. Explained in plain language.</h2>
          <Ledger
            className="au-ledger"
            caption="Fictional January, the same example as the home page"
            rows={[
              { label: "Income", value: money(sample.income) },
              { op: "−", label: "Spending and debt payment", value: money(String(BigInt(sample.expenses) + BigInt(sample.debt))) },
              { op: "−", label: "Emergency savings top-up", value: money(sample.reserve) },
              { op: "−", label: "Extra cash buffer", value: money(sample.buffer) },
              { op: "=", kind: "total", label: "Left in this example", value: money(sample.contribution) },
            ]}
          />
          <p className="au-side-note">Fictional figures: spending, debt, emergency savings and buffer follow fixed illustrative rules.</p>
          <p className="au-side-note">This is an example, not verified investment capacity and not a recommendation.</p>
          <p className="au-side-note">If you leave a number out, it stays marked as unknown. We don't guess missing numbers.</p>
        </aside>
      </div>
    </div>
  );
}

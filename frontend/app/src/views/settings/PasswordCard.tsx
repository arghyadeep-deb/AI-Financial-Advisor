import { useState, type FormEvent } from "react";
import { api, session } from "../../lib";
import { Banner, Button, Card, Field, TextInput } from "../../ui";

export function PasswordCard() {
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<React.ReactNode>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setNote(null); setBusy(true);
    const r = await api("/auth/password-change", { method: "POST", reauth: true, body: { password: cur, new_password: next } });
    setBusy(false); setCur(""); setNext("");
    if (r.status === 204 || r.ok) { session.clear(); return; }      // every token was revoked: back to login
    setNote(<Banner kind="bad">{r.error}</Banner>);
  }

  return (
    <Card title="Password">
      <form className="set-form" onSubmit={submit} noValidate>
        <div aria-live="polite">{note}</div>
        <Field label="Current password" id="pw_cur"><TextInput type="password" autoComplete="current-password" maxLength={128} value={cur} onChange={(e) => setCur(e.target.value)} /></Field>
        <Field label="New password" id="pw_new" hint="Changing it signs you out everywhere."><TextInput type="password" autoComplete="new-password" maxLength={128} value={next} onChange={(e) => setNext(e.target.value)} /></Field>
        <div><Button variant="primary" type="submit" loading={busy} loadingLabel="Changing…">Change password</Button></div>
      </form>
    </Card>
  );
}

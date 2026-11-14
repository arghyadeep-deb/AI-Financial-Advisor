import { useState, type FormEvent } from "react";
import { api, session } from "../../lib";
import { fetchBlob } from "../../legacy/api.js";
import { Banner, Button, Card, Field, TextInput, toast } from "../../ui";
import { whenText } from "./when";

/** Download everything we hold. Asks for the password again; the password is never left in the field. */
export function ExportCard() {
  const [pw, setPw] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<React.ReactNode>(null);

  async function download(id: string) {
    const blob = await fetchBlob(`/privacy/exports/${id}/download`);
    if (!blob) { setNote(<Banner kind="bad">The file is no longer available. Prepare it again.</Banner>); return; }
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "account-export.json";
    document.body.appendChild(a); a.click(); a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setNote(null);
    if (!pw) { setNote(<Banner kind="bad">Enter your password.</Banner>); return; }
    setBusy(true);
    const r = await api("/privacy/exports", { method: "POST", reauth: true, body: { password: pw } });
    setBusy(false); setPw("");
    if (!r.ok) { setNote(<Banner kind="bad">{r.error}</Banner>); return; }
    const id = r.data.id;
    setNote(<>
      <Banner kind="ok">{"Your file is ready until " + whenText(r.data.expires_at) + "."}</Banner>
      <div className="set-after"><Button variant="primary" onClick={() => void download(id)}>Download my data (JSON)</Button></div>
    </>);
  }

  return (
    <Card title="Download your data">
      <form className="set-form" onSubmit={submit} noValidate>
        <div aria-live="polite">{note}</div>
        <Field label="Your password" id="ex_pw" hint="We ask again because this contains all your data. The file is ready for a short time only.">
          <TextInput type="password" autoComplete="current-password" maxLength={128} value={pw} onChange={(e) => setPw(e.target.value)} />
        </Field>
        <div><Button type="submit" loading={busy} loadingLabel="Preparing…">Prepare my download</Button></div>
      </form>
    </Card>
  );
}

/** Close the account: password and the word DELETE, then a receipt that is shown once. */
export function DeleteCard() {
  const [pw, setPw] = useState("");
  const [word, setWord] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<React.ReactNode>(null);
  const [done, setDone] = useState<{ token: string; held: boolean } | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setNote(null);
    if (word.trim() !== "DELETE") { setNote(<Banner kind="bad">Type DELETE exactly to confirm.</Banner>); return; }
    if (!pw) { setNote(<Banner kind="bad">Enter your password.</Banner>); return; }
    setBusy(true);
    const r = await api("/privacy/deletion", { method: "POST", reauth: true, body: { password: pw } });
    setPw("");
    if (!r.ok) { setBusy(false); setNote(<Banner kind="bad">{r.error}</Banner>); return; }
    setDone({ token: r.data.receipt_token || "", held: r.data.status === "held" });
  }

  async function copy(token: string) {
    try { await navigator.clipboard.writeText(token); toast("Receipt copied."); } catch { toast("Could not copy. Select the receipt and copy it."); }
  }

  if (done) {
    return (
      <Card title="Delete your account">
        <div className="set-form">
          <Banner kind="ok" lead="Your account has been closed.">{done.held ? "Deletion is on hold and will finish when the hold ends." : "Your data was removed from the live system."}</Banner>
          <p>Keep this receipt. It is the only proof of your request and cannot be shown again.</p>
          <Field label="Deletion receipt" id="del_receipt"><TextInput readOnly value={done.token} /></Field>
          <div className="set-actions">
            <Button variant="primary" onClick={() => session.clear()}>I saved it - sign out</Button>
            <Button onClick={() => void copy(done.token)}>Copy receipt</Button>
          </div>
        </div>
      </Card>
    );
  }

  return (
    <Card title="Delete your account">
      <form className="set-form" onSubmit={submit} noValidate>
        <Banner kind="warn" lead="This cannot be undone.">
          Your account and the data we hold are removed and you are signed out everywhere. Copies in backups may remain until their retention period ends; that period is not yet approved, so we cannot give a date.
        </Banner>
        <div aria-live="polite">{note}</div>
        <Field label="Your password" id="del_pw"><TextInput type="password" autoComplete="current-password" maxLength={128} value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
        <Field label="Type DELETE to confirm" id="del_word"><TextInput autoComplete="off" maxLength={10} value={word} onChange={(e) => setWord(e.target.value)} /></Field>
        <div><Button variant="danger" type="submit" loading={busy} loadingLabel="Deleting…">Delete my account</Button></div>
      </form>
    </Card>
  );
}

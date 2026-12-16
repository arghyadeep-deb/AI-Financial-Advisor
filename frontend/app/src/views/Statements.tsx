import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api } from "../lib";
import { Banner, Button, EmptyState, Field, LinkButton, PageHeader, Select, SkeletonRows, TextInput } from "../ui";
import { Section, SectionCard, useIsMounted } from "./money/common";
import { Imports } from "./statements/Imports";
import { Mapped } from "./statements/Mapped";
import "./money/money.css";

type Account = { id: string; label: string; token: string };
const SUB = "Upload a statement, check it, then confirm it before anything counts.";

export function Statements() {
  const mounted = useIsMounted();
  const [fmt, setFmt] = useState<any>(undefined);
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [accErr, setAccErr] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const refresh = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => { (async () => { const r = await api("/statement-formats"); if (mounted.current) setFmt(r.ok ? r.data : null); })(); }, [mounted]);
  const enabled = !!(fmt && fmt.enabled);
  useEffect(() => {
    if (!enabled) return;
    (async () => { const r = await api("/statement-accounts"); if (!mounted.current) return; if (r.ok) { setAccounts(r.data); setAccErr(null); } else setAccErr(r.error); })();
  }, [enabled, tick, mounted]);

  // add account
  const [label, setLabel] = useState(""); const [token, setToken] = useState(""); const [addMsg, setAddMsg] = useState<string | null>(null);
  async function addAccount(e: FormEvent) {
    e.preventDefault(); setAddMsg(null);
    const d = await api("/statement-accounts", { method: "POST", body: { label: label.trim(), token: token.trim(), account_type: "synthetic_debit" } });
    if (d.ok) { setLabel(""); setToken(""); refresh(); } else setAddMsg(d.error);
  }
  // upload
  const [upAcct, setUpAcct] = useState(""); const [file, setFile] = useState<File | null>(null); const [upMsg, setUpMsg] = useState<{ kind: "ok" | "bad"; text: string } | null>(null); const [upBusy, setUpBusy] = useState(false);
  async function upload(e: FormEvent) {
    e.preventDefault(); setUpMsg(null);
    if (!file) { setUpMsg({ kind: "bad", text: "Choose a file first." }); return; }
    setUpBusy(true);
    const bytes = await file.arrayBuffer();
    const d = await api(`/statement-accounts/${upAcct || accounts![0].id}/uploads`, { method: "POST", raw: bytes, contentType: file.name.toLowerCase().endsWith(".csv") ? "text/csv" : "text/plain" });
    setUpBusy(false);
    if (d.ok) { setUpMsg({ kind: "ok", text: "Uploaded. It is being read; this page shows its status below." }); refresh(); } else setUpMsg({ kind: "bad", text: d.error || "The upload failed." });
  }

  if (fmt === undefined) return <><PageHeader title="Statements" subtitle={SUB} /><div aria-busy="true"><SkeletonRows rows={4} /></div></>;
  if (!enabled) {
    return (
      <>
        <PageHeader title="Statements" subtitle={SUB} />
        <EmptyState illustration="ledger" title="Statement upload is not available yet"
          actions={<><LinkButton variant="primary" href="#/profile">Update your profile</LinkButton><LinkButton href="#/planning">Open your plan</LinkButton></>}>
          <p>When it opens, you will upload a bank statement or a CSV, check every row, and confirm it. Nothing counts until you do. Monthly reports are built from what you confirm.</p>
          <p>Meanwhile, your profile, health score and plan all work without a statement.</p>
        </EmptyState>
      </>
    );
  }

  const rows = accounts || [];
  // Text PDFs are accepted only while the server says so (pilot preview); otherwise everything reads as before.
  const pdf = fmt.pdf === "text_only" && fmt.max_pages > 0 ? { maxBytes: Number(fmt.max_bytes) || 0, maxPages: Number(fmt.max_pages) } : null;
  return (
    <>
      <PageHeader title="Statements" subtitle={SUB} />
      <div className="mn-gap"><Banner kind="info">{pdf ? "Nothing is added to your records until you confirm it. This is a limited preview: bank CSVs, text PDF statements and the sample format." : "Nothing is added to your records until you confirm it. This is a limited preview: sample format only, no PDF."}</Banner></div>
      <ol className="mn-steps" aria-label="Import steps" data-testid="import-steps" style={{ listStyle: "none", display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", padding: 0, margin: "0 0 16px" }}>
        {[["1", "Upload", "Choose your account and a CSV or text statement, and check the rows it shows."], ["2", "Review", "Look over each imported row, fix categories and see whether the balances add up."], ["3", "Confirm", "Confirm the import. Nothing counts toward your records until you do."]].map(([n, t, d]) => (
          <li key={n}><p className="mn-strong">Step {n}: {t}</p><p className="mn-note">{d}</p></li>
        ))}
      </ol>
      <SectionCard>
        <Section id="st-before" title="Before you upload" hint="What is accepted and what happens to your file.">
          <ul className="mn-bullets">
            {pdf ? (
              <li>Accepted: CSV or plain-text files, and text PDF statements downloaded from your bank's net banking (up to {pdf.maxPages} pages). Not accepted: password-protected PDFs (no password is ever asked for or kept; download a copy without one), photos and scanned pages (nothing is read by OCR).</li>
            ) : (
              <li>Accepted: CSV or plain-text files. Not accepted yet: PDFs (including password-protected ones; no password is ever asked for or kept), photos and scanned pages (nothing is read by OCR).</li>
            )}
            <li>Tested formats: CSV with Date, Description, Debit, Credit and Balance columns (or a single signed Amount column), and text-based statements. PDFs from some bank layouts may not read; a CSV export from your bank is the reliable route.</li>
            <li>Your file is stored encrypted and kept for {fmt.source_retention_days || "a limited number of"} days, then removed.</li>
            <li>File contents are never sent to an AI model or any outside service.</li>
            <li>You can export or delete your data any time from <a href="#/settings">Settings</a>.</li>
          </ul>
        </Section>
        <Section id="st-accounts" title="Accounts" hint="Each statement belongs to an account you name.">
          {accErr ? <Banner kind="bad">{accErr}</Banner> : rows.length ? (
            <ul className="mn-list">{rows.map((a) => <li key={a.id}><div className="mn-list-row"><div className="mn-list-main"><div className="mn-list-name">{a.label}</div><div className="mn-list-sub">{a.token}</div></div></div></li>)}</ul>
          ) : <div className="mn-empty"><p className="mn-strong">No accounts yet.</p><p className="mn-note">Add one below, then upload a statement for it.</p></div>}
          <form className="mn-form" onSubmit={addAccount} noValidate aria-label="Add an account">
            <div className="mn-grid">
              <Field label="Name you will recognise" id="acct_label"><TextInput maxLength={60} value={label} onChange={(e) => setLabel(e.target.value)} /></Field>
              <Field label="Account token from the file header" id="acct_token" hint="Only needed for the sample text format. For a bank CSV, any short code works, such as the last 4 digits of the account."><TextInput maxLength={60} value={token} onChange={(e) => setToken(e.target.value)} /></Field>
            </div>
            {addMsg ? <Banner kind="bad">{addMsg}</Banner> : null}
            <div className="mn-actions"><Button type="submit">Add account</Button></div>
          </form>
        </Section>
        <Section id="st-upload" title="Upload a sample-format file" hint={pdf ? "This box is only for Advisor's own sample file layout. For your bank's statement, use \"Upload a CSV or PDF (tested formats)\" just below." : "This box is only for Advisor's own sample file layout. For your bank's statement, use \"Upload a CSV (tested format)\" just below."}>
          {!rows.length ? <p className="mn-note-2">Add an account first.</p> : (
            <form className="mn-form" onSubmit={upload} noValidate aria-label="Upload a statement">
              <div className="mn-grid">
                <Field label="Account" id="up_acct">
                  <Select options={rows.map((a) => ({ value: a.id, label: a.label }))} value={upAcct || rows[0].id} onChange={(e) => setUpAcct(e.target.value)} />
                </Field>
                <Field label="Statement file (text or CSV)" id="up_file">
                  <input id="up_file" className="ui-input mn-file" type="file" accept=".csv,.txt,text/csv,text/plain" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                </Field>
              </div>
              <div aria-live="polite">{upMsg ? <Banner kind={upMsg.kind}>{upMsg.text}</Banner> : null}</div>
              <div className="mn-actions"><Button type="submit" variant="primary" loading={upBusy} loadingLabel="Uploading…">Upload</Button></div>
            </form>
          )}
        </Section>
        {rows.length ? <Section id="st-csv" title={pdf ? "Upload a CSV or PDF (tested formats)" : "Upload a CSV (tested format)"} hint={pdf ? "Map a CSV's columns yourself, or choose a text PDF statement. You check every row first." : "Map the columns yourself. You check every row first."}><Mapped accounts={rows} onChange={refresh} pdf={pdf} /></Section> : null}
        <Section id="st-imports" title="Your imports" hint="Each upload waits for your review before it counts." stack><Imports tick={tick} onChange={refresh} /></Section>
      </SectionCard>
    </>
  );
}

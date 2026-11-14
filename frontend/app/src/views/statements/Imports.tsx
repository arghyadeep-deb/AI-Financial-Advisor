import { useEffect, useState } from "react";
import { api } from "../../lib";
import { formatDate } from "../../format";
import { Banner, Button, Checkbox, Ledger, Select, Skeleton, StatusDot, Table } from "../../ui";
import type { Status } from "../../ui";
import { newKey } from "../money/common";
import { groupIndian } from "../../format";

const STATE: Record<string, [string, Status]> = {
  queued: ["Waiting to be read", "neutral"], needs_review: ["Needs your review", "warn"], completed: ["Imported", "ok"], cancelled: ["Cancelled", "neutral"],
  quarantined: ["Stopped for safety", "bad"], reversed: ["Undone", "neutral"], failed: ["Failed", "bad"],
};
const op = (rev: number, reason: string) => ({ expected_revision: rev, idempotency_key: newKey() + newKey(), reason });
const paise = (value: unknown): bigint | null => {
  if (typeof value === "number" && Number.isSafeInteger(value)) return BigInt(value);
  if (typeof value === "string" && /^-?\d+$/.test(value)) return BigInt(value);
  return null;
};
const exactPaise = (value: bigint | null) => {
  if (value === null) return "unknown";
  const digits = (value < 0n ? -value : value).toString().padStart(3, "0");
  return (value < 0n ? "−" : "") + "₹" + groupIndian(digits.slice(0, -2)) + "." + digits.slice(-2);
};

function Review({ job, onChange }: { job: any; onChange: () => void }) {
  const [rows, setRows] = useState<any[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [choice, setChoice] = useState<Record<string, string>>({});
  const [ack, setAck] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [digest, setDigest] = useState<string | null>(null);
  const [conflicted, setConflicted] = useState(false);
  useEffect(() => {
    let active = true;
    setRows(null); setErr(null); setDigest(null); setConflicted(false); setChoice({});
    (async () => {
      const all: any[] = [];
      const ids = new Set<string>();
      let receipt: string | null = null;
      while (true) {
        const r = await api(`/statement-imports/${job.id}/rows?offset=${all.length}&limit=100`);
        if (!active) return;
        if (!r.ok) { setErr(r.error); return; }
        if (!Array.isArray(r.data)) { setErr("Could not load the review. Please reload it."); return; }
        if (!r.data.length) break;
        for (const row of r.data) {
          if (typeof row.id !== "string" || ids.has(row.id) || typeof row.review_digest !== "string" || !row.review_digest || (receipt !== null && receipt !== row.review_digest)) {
            setErr("The review changed and must be reloaded."); return;
          }
          receipt = row.review_digest; ids.add(row.id); all.push(row);
        }
      }
      setDigest(receipt); setRows(all);
    })();
    return () => { active = false; };
  }, [job.id, job.revision]);
  if (err) return <Banner kind="bad">{err}</Banner>;
  if (!rows) return <div aria-busy="true"><Skeleton w={60} /></div>;
  const canResume = (job.allowed_actions || []).includes("resume");
  const canCancel = (job.allowed_actions || []).includes("cancel");
  const difference = paise(job.difference_paise);
  const mismatch = difference !== null && difference !== 0n;
  const unverified = difference === null;
  const sum = (positive: boolean): bigint | null => {
    let total = 0n;
    for (const row of rows) {
      const amount = paise(row.amount_paise);
      if (amount === null) return null;
      if (positive ? amount > 0n : amount < 0n) total += positive ? amount : -amount;
    }
    return total;
  };

  async function confirm() {
    setMsg(null); setBusy(true);
    const decisions = rows!.filter((r) => choice[r.id] && choice[r.id] !== "keep").map((r) => {
      const v = choice[r.id];
      // The backend requires the row's category on every decision; send the category the row already shows.
      return v.startsWith("m:") ? { row_id: r.id, category: r.category, match_entry_id: v.slice(2) } : { row_id: r.id, category: r.category, distinct: true };
    });
    const d = await api(`/statement-imports/${job.id}/resume`, { method: "POST", body: { ...op(job.revision, "Reviewed and confirmed by the account owner"), decisions, reviewed_row_ids: rows!.map((r) => r.id), review_digest: digest, acknowledge_unverified: ack } });
    setBusy(false);
    if (d.ok) onChange(); else if (d.status === 409) { setConflicted(true); setMsg("The review changed and must be reloaded."); } else setMsg(d.error);
  }
  async function cancel() {
    const d = await api(`/statement-imports/${job.id}/cancel`, { method: "POST", body: op(job.revision, "Cancelled by the account owner") });
    if (d.ok) onChange(); else setMsg(d.error);
  }

  return (
    <div className="mn-stack">
      {mismatch ? <Banner kind="bad" lead="The numbers do not add up.">Opening balance plus the entries does not equal the closing balance (off by {exactPaise(difference)}). This file cannot be imported.</Banner> : null}
      {unverified ? <Banner kind="warn" lead="Balances not verified.">You can still import, but these days will count as unverified.</Banner> : null}
      <Ledger caption="Summary of this import" rows={[
        { label: "Entries", value: String(rows.length) },
        { label: "Money in", op: "+", value: exactPaise(sum(true)) },
        { label: "Money out", op: "−", value: exactPaise(sum(false)) },
        { label: "Balance check", kind: "sub", value: difference === 0n ? "Matches" : unverified ? "Unverified" : "Off by " + exactPaise(difference) },
      ]} />
      <Table caption="Rows to review" captionHidden minWidth={680} columns={[
        { key: "d", header: "Date", render: (r: any) => formatDate(r.posting_date) },
        { key: "t", header: "Description", render: (r: any) => r.description },
        { key: "a", header: "Amount", align: "right", render: (r: any) => exactPaise(paise(r.amount_paise)) },
        { key: "c", header: "Category", render: (r: any) => r.category },
        { key: "x", header: "Decision", render: (r: any) => (
          <Select aria-label={"Decision for row " + r.source_row} value={choice[r.id] || "keep"} onChange={(e) => setChoice((c) => ({ ...c, [r.id]: e.target.value }))}>
            <option value="keep">Add as new entry</option>
            {(r.candidate_entry_ids || []).map((id: string) => <option key={id} value={"m:" + id}>Same as an existing entry</option>)}
            {(r.candidate_entry_ids || []).length ? <option value="distinct">Different from those entries</option> : null}
          </Select>) },
      ]} rows={rows} getKey={(r: any) => r.id} />
      {unverified ? <Checkbox id={"ack_" + job.id} label="Import anyway, balances unverified" checked={ack} onChange={(e) => setAck(e.target.checked)} /> : null}
      {msg ? <Banner kind="bad">{msg}</Banner> : null}
      <div className="mn-actions">
        {canResume ? <Button variant="primary" disabled={mismatch || (unverified && !ack) || !digest || conflicted} loading={busy} onClick={() => void confirm()}>Confirm import</Button> : <p className="mn-note">This import cannot be confirmed. Check the error and upload a corrected file.</p>}
        {canCancel ? <Button onClick={() => void cancel()}>Cancel this import</Button> : null}
      </div>
    </div>
  );
}

export function Imports({ tick, onChange }: { tick: number; onChange: () => void }) {
  const [jobs, setJobs] = useState<any[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { (async () => { const r = await api("/statement-imports"); if (r.ok) { setJobs(r.data); setErr(null); } else setErr(r.error); })(); }, [tick]);
  if (err) return <Banner kind="bad">{err}</Banner>;
  if (!jobs) return <div aria-busy="true"><Skeleton w={50} /></div>;
  return (
    <div className="mn-stack">
      {jobs.length ? (
        <ul className="mn-list">
          {jobs.map((job) => {
            const [label, st] = STATE[job.state] || [job.state, "neutral" as Status];
            return (
              <li key={job.id}>
                <div className="mn-list-row">
                  <div className="mn-list-main"><div className="mn-list-name">{job.start_date ? formatDate(job.start_date) : "?"} to {job.end_date ? formatDate(job.end_date) : "?"}</div>
                    {job.error_code ? <div className="mn-list-sub">{job.error_code === "unsupported_pdf" ? "PDF statements are not supported yet. " : ""}{job.error_message || "(" + job.error_code + ")"}</div> : null}</div>
                  <StatusDot status={st}>{label}</StatusDot>
                </div>
                {job.state === "needs_review" ? <div className="mn-disc-body"><Review job={job} onChange={onChange} /></div> : null}
              </li>
            );
          })}
        </ul>
      ) : (
        <div className="mn-empty"><p className="mn-strong">Nothing uploaded yet.</p><p className="mn-note">Upload a statement file above. You review every row before anything counts.</p></div>
      )}
      <div><Button onClick={onChange}>Refresh status</Button></div>
    </div>
  );
}

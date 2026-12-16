import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../../lib";
import { Banner, Button, Checkbox, EmptyState, Field, Icon, Select, SkeletonRows, TextInput } from "../../ui";
import { badAmount, failureBanner, isUnavailable, newKey, paiseText, paiseToRupees, rupeesToPaise } from "../household/common";
import { formatDate } from "../../format";

type Policy = Record<string, any>;
type Book = { revision: number; created_at?: string; data: { policies: Policy[] } };

const FACTS: [string, string, "text" | "money" | "date" | string[]][] = [
  ["policy_type", "Policy type", ["unknown", "life", "health", "property", "other"]],
  ["insurer", "Insurer", "text"], ["coverage_paise", "Coverage (₹)", "money"], ["premium_paise", "Premium (₹)", "money"],
  ["renewal_date", "Renewal date", "date"], ["exclusions", "Exclusions", "text"], ["waiting_period", "Waiting period", "text"], ["dependent_coverage", "Dependent coverage", "text"],
];
const TYPE_NAMES: Record<string, string> = { unknown: "Not sure", life: "Life", health: "Health", property: "Property", other: "Other" };
/** Friendly wording for a policy fact entered without its evidence or declaration reference. */
function missingEvidenceText(label: string | null): string {
  return label ? `Add the ${label.toLowerCase()} document reference to continue.` : "Add the policy document reference to continue.";
}

const CHECKS: [string, string][] = [
  ["nominee_check_complete", "Nominee checklist complete"], ["emergency_location_check_complete", "Emergency document location checklist complete"],
  ["reminder_opt_in", "Opt in to in-app renewal reminder"], ["archived", "Archived"],
];

/** Add or edit one policy. It keeps the revision it was opened with, so a stale save is a conflict that keeps the input. */
function PolicyEditor({ book, item, index, onSaved }: { book: Book; item?: Policy; index?: number; onSaved: (book: Book, index: number | null) => void }) {
  const base = useRef(book);
  const pending = useRef<{ signature: string; key: string } | null>(null);
  const [reference, setReference] = useState<string>(item?.reference ?? "");
  const [facts, setFacts] = useState<Record<string, string>>(() => Object.fromEntries(FACTS.map(([k, , type]) => [k, type === "money" ? paiseToRupees(item?.[k]) : String(item?.[k] ?? (k === "policy_type" ? "unknown" : ""))])));
  const [evidence, setEvidence] = useState<Record<string, string>>(() => Object.fromEntries(FACTS.map(([k]) => [k, String(item?.evidence?.[k] ?? "")])));
  const [flags, setFlags] = useState<Record<string, boolean>>(() => Object.fromEntries(CHECKS.map(([k]) => [k, !!item?.[k]])));
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<ReactNode>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    const policy: Policy = { reference: reference.trim(), source: "user_declared", evidence: {} };
    for (const [key, label, type] of FACTS) {
      const value = facts[key].trim();
      policy[key] = value === "" ? null : type === "money" ? rupeesToPaise(value) : value;
      if (value !== "" && policy[key] === null) { setMsg(<Banner kind="bad">{label + ": " + badAmount}</Banner>); return; }
      if (evidence[key].trim()) policy.evidence[key] = evidence[key].trim();
      if (value !== "" && value !== "unknown" && !evidence[key].trim()) {
        setMsg(<Banner kind="bad">{missingEvidenceText(label)}</Banner>);
        return;
      }
    }
    for (const [key] of CHECKS) policy[key] = flags[key];
    const policies = [...base.current.data.policies];
    if (item && index !== undefined) policies[index] = policy; else policies.push(policy);
    const signature = JSON.stringify([policies, reason]);
    if (!pending.current || pending.current.signature !== signature) pending.current = { signature, key: newKey() };
    setBusy(true);
    const r = await api("/policies", { method: "POST", body: { expected_revision: base.current.revision, idempotency_key: pending.current.key, reason: reason.trim(), data: { policies } } });
    setBusy(false);
    if (!r.ok) { setMsg(/evidence reference/i.test(r.error ?? "") ? <Banner kind="bad">{missingEvidenceText(null)}</Banner> : failureBanner(r)); return; }
    onSaved(r.data, item && index !== undefined ? index : null);
  }

  return (
    <form className="pr-form" onSubmit={submit} noValidate>
      <Field label="Policy reference"><TextInput value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
      {FACTS.map(([key, label, type]) => (
        <div className="pr-pair" key={key}>
          <Field label={label + " (blank means unknown)"}>
            {Array.isArray(type)
              ? <Select options={type.map((o) => ({ value: o, label: TYPE_NAMES[o] ?? o }))} value={facts[key]} onChange={(e) => setFacts({ ...facts, [key]: e.target.value })} />
              : <TextInput type={type === "money" ? "text" : type} {...(type === "money" ? { inputMode: "decimal" as const } : {})} value={facts[key]} onChange={(e) => setFacts({ ...facts, [key]: e.target.value })} />}
          </Field>
          <Field label={label + " evidence / declaration reference"}><TextInput value={evidence[key]} onChange={(e) => setEvidence({ ...evidence, [key]: e.target.value })} /></Field>
        </div>
      ))}
      <div>{CHECKS.map(([key, label]) => <Checkbox key={key} label={label} checked={flags[key]} onChange={(e) => setFlags({ ...flags, [key]: e.target.checked })} />)}</div>
      <Field label="Reason for policy change"><TextInput value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      <div aria-live="polite" className="pr-msg">{msg}</div>
      <div><Button variant="primary" type="submit" loading={busy} loadingLabel="Saving…">{item ? "Save policy" : "Add policy"}</Button></div>
    </form>
  );
}

function PolicyFacts({ item, book }: { item: Policy; book: Book }) {
  return (
    <div className="pr-facts">
      <p>{"Source: " + (item.source === "user_declared" ? "entered by you" : item.source) + " • personal inventory • recorded date: " + (book.created_at ? formatDate(book.created_at) : "unknown")}</p>
      {FACTS.map(([key, label]) => (
        <p key={key}>{label + ": " + (key.endsWith("_paise") ? paiseText(item[key]) : item[key] ?? "unknown") + " • evidence: " + (item.evidence?.[key] ?? "unknown")}</p>
      ))}
      {CHECKS.map(([key, label]) => <p key={key}>{label + ": " + (item[key] ? "Yes" : "No")}</p>)}
    </div>
  );
}

const Disclosure = ({ summary, children }: { summary: string; children: ReactNode }) => (
  <details className="hh-disc"><summary><span>{summary}</span><Icon name="chevron" size={16} /></summary><div className="hh-disc-body">{children}</div></details>
);

/** Insurance policies you declare yourself. Nothing is assessed: no adequacy view, no succession advice. */
export function ProtectionBody() {
  const [phase, setPhase] = useState<"loading" | "disabled" | "missing" | "error" | "ready">("loading");
  const [book, setBook] = useState<Book | null>(null);
  const [problem, setProblem] = useState<ReactNode>(null);
  const [startBusy, setStartBusy] = useState(false);
  const [startNote, setStartNote] = useState<ReactNode>(null);
  const [nonce, setNonce] = useState<Record<string, number>>({});
  const startKey = useRef(newKey());

  useEffect(() => {
    let alive = true;
    (async () => {
      // Capability first: disabled, empty and data are different states; creation is offered only when empty.
      const cap = await api("/capabilities/protection");
      if (!alive) return;
      if (!cap.ok) {
        if (isUnavailable(cap)) setPhase("disabled"); else { setProblem(failureBanner(cap)); setPhase("error"); }
        return;
      }
      if (cap.data?.state === "disabled") { setPhase("disabled"); return; }
      if (cap.data?.state === "empty") { setPhase("missing"); return; }
      const r = await api("/policies");
      if (!alive) return;
      if (r.ok) { setBook(r.data); setPhase("ready"); }
      else if (isUnavailable(r)) setPhase("missing");
      else { setProblem(failureBanner(r)); setPhase("error"); }
    })();
    return () => { alive = false; };
  }, []);

  async function start() {
    setStartBusy(true); setStartNote(null);
    const r = await api("/policies", { method: "POST", body: { expected_revision: 0, idempotency_key: startKey.current, reason: "Explicit synthetic protection initialization", data: { policies: [] } } });
    setStartBusy(false);
    if (r.ok) { setBook(r.data); setPhase("ready"); return; }
    setStartNote(failureBanner(r));
  }

  if (phase === "loading") return <div aria-busy="true"><SkeletonRows rows={4} /></div>;
  if (phase === "error") return <>{problem}</>;
  if (phase === "disabled") {
    return (
      <EmptyState illustration="ledger" title="Protection is not available in this build">
        <p>Insurance records are switched off here, so nothing can be created. Your other pages are unaffected.</p>
      </EmptyState>
    );
  }
  if (phase === "missing" || !book) {
    return (
      <>
        <EmptyState illustration="ledger" title="No policies recorded yet"
          actions={<Button variant="primary" loading={startBusy} loadingLabel="Starting…" onClick={() => void start()}>Start a test list</Button>}>
          <p>You have not added any insurance policies on this account yet.</p>
          <p>Start one to try the preview. You type in your own policies, and nothing is checked with an insurer.</p>
        </EmptyState>
        {startNote ? <div className="hh-after">{startNote}</div> : null}
      </>
    );
  }

  function saved(next: Book, index: number | null) {
    setBook(next);
    setNonce((n) => (index === null ? { ...n, add: (n.add || 0) + 1 } : { ...n, ["p" + index]: (n["p" + index] || 0) + 1 }));
  }

  return (
    <div className="hh-stack">
      <Banner kind="info">These are the policies you typed in. The app doesn't judge whether your cover is enough or give advice on wills and nominees.</Banner>
      <p className="hh-rev">{book.revision === 1 ? "Saved once" : "Saved " + book.revision + " times"}</p>
      <div className="hh-list">
        {book.data.policies.length === 0 ? <p className="muted">No policies added yet. Use "Add insurance policy" below to record your term, health or other cover.</p> : null}
        {book.data.policies.map((p, i) => (
          <Disclosure key={`${i}-${nonce["p" + i] || 0}`} summary={"Policy " + p.reference}>
            <PolicyFacts item={p} book={book} />
            <PolicyEditor book={book} item={p} index={i} onSaved={saved} />
          </Disclosure>
        ))}
        <Disclosure summary="Add insurance policy">
          <PolicyEditor key={nonce.add || 0} book={book} onSaved={saved} />
        </Disclosure>
      </div>
    </div>
  );
}

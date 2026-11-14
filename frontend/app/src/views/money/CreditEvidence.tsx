/** Optional evidence behind a credit score entry: its scale, a local reference label, a discrepancy note and card balances.
 *  Everything here is user-reported. Nothing is verified, merged into a trend or turned into an eligibility answer. */
import { Banner, Button, Field, MoneyInput, TextInput } from "../../ui";
import { formatDate, formatPaise } from "../../format";
import { toPaise } from "./common";

export type CardRow = { label: string; balance: number | null; limit: number | null; due: number | null; date: string };
export type Evidence = { min: string; max: string; ref: string; note: string; cards: CardRow[] };
export const blankEvidence = (): Evidence => ({ min: "300", max: "900", ref: "", note: "", cards: [] });
const MAX_CARDS = 20;
/** The range to check a typed score against. A blank or half-typed range falls back to 300 to 900; 0 is a valid lowest score. */
export function scoreRange(e: Evidence): [number, number] {
  const lo = /^\d+$/.test(e.min.trim()) ? Number(e.min) : 300, hi = /^\d+$/.test(e.max.trim()) ? Number(e.max) : 900;
  return lo < hi ? [lo, hi] : [300, 900];
}

/** Request fields for the evidence, or the first problem in plain words. */
export function evidenceBody(e: Evidence): { body: Record<string, unknown> } | { error: string } {
  const min = Number(e.min), max = Number(e.max);
  if (!/^\d+$/.test(e.min.trim()) || !/^\d+$/.test(e.max.trim()) || min >= max) return { error: "The score range needs a lowest number below the highest." };
  if (e.ref.trim() && !/^[A-Za-z0-9_-]{1,80}$/.test(e.ref.trim())) return { error: "A reference can use letters, numbers, dashes and underscores only." };
  const body: Record<string, unknown> = { scale_min: min, scale_max: max };
  if (e.ref.trim()) body.evidence_reference = e.ref.trim();
  if (e.note.trim()) body.discrepancy = e.note.trim().slice(0, 200);
  const cards = e.cards.filter((c) => c.label.trim() || c.balance !== null || c.limit !== null || c.due !== null || c.date);
  for (const c of cards) {
    if (!c.label.trim()) return { error: "Give each card a name, or remove the row." };
    if (c.limit !== null && c.limit <= 0) return { error: "A card limit must be above zero, or left blank if you don't know it." };
  }
  if (cards.length) {
    body.cards = cards.map((c) => ({
      label: c.label.trim().slice(0, 40),
      balance_paise: c.balance === null ? null : toPaise(c.balance),
      limit_paise: c.limit === null ? null : toPaise(c.limit),
      minimum_due_paise: c.due === null ? null : toPaise(c.due),
      due_date: c.date || null,
    }));
  }
  return { body };
}

export function EvidenceFields({ value, onChange }: { value: Evidence; onChange: (e: Evidence) => void }) {
  const set = (patch: Partial<Evidence>) => onChange({ ...value, ...patch });
  const setCard = (i: number, patch: Partial<CardRow>) => set({ cards: value.cards.map((c, j) => (j === i ? { ...c, ...patch } : c)) });
  return (
    <details className="cr-more">
      <summary>More about this score (optional)</summary>
      <div className="cr-more-body">
        <p className="mn-note">Everything here is what you tell us. It is not checked with a bureau, not combined into a trend, and never used to say whether you would get a loan.</p>
        <div className="mn-grid">
          <Field label="Lowest possible score" id="ce_min" hint="Most Indian bureau scores run 300 to 900."><TextInput inputMode="numeric" value={value.min} onChange={(e) => set({ min: e.target.value.replace(/\D/g, "").slice(0, 5) })} /></Field>
          <Field label="Highest possible score" id="ce_max"><TextInput inputMode="numeric" value={value.max} onChange={(e) => set({ max: e.target.value.replace(/\D/g, "").slice(0, 5) })} /></Field>
          <Field label="Your own reference" id="ce_ref" optional hint="A short label for where you keep the report. Not a link or a file."><TextInput maxLength={80} autoComplete="off" value={value.ref} onChange={(e) => set({ ref: e.target.value })} /></Field>
          <Field label="Something looks wrong" id="ce_note" optional hint="Say what does not match. We keep the note and point you to the bureau's own dispute process."><TextInput maxLength={200} autoComplete="off" value={value.note} onChange={(e) => set({ note: e.target.value })} /></Field>
        </div>
        <h3 className="cr-more-h">Cards you hold</h3>
        {value.cards.length === 0 ? <p className="mn-note">Add a card to record its balance and limit. A blank amount stays unknown, never zero.</p> : null}
        {value.cards.map((c, i) => (
          <fieldset key={i} className="cr-card-row">
            <legend>Card {i + 1}</legend>
            <div className="mn-grid">
              <Field label="Card name" id={"ce_c" + i + "_label"}><TextInput maxLength={40} autoComplete="off" value={c.label} onChange={(e) => setCard(i, { label: e.target.value })} /></Field>
              <Field label="Balance owed" id={"ce_c" + i + "_bal"} optional><MoneyInput decimals value={c.balance} onChange={(v) => setCard(i, { balance: v })} /></Field>
              <Field label="Credit limit" id={"ce_c" + i + "_lim"} optional><MoneyInput decimals value={c.limit} onChange={(v) => setCard(i, { limit: v })} /></Field>
              <Field label="Minimum due" id={"ce_c" + i + "_due"} optional><MoneyInput decimals value={c.due} onChange={(v) => setCard(i, { due: v })} /></Field>
              <Field label="Due date" id={"ce_c" + i + "_date"} optional><TextInput type="date" value={c.date} onChange={(e) => setCard(i, { date: e.target.value })} /></Field>
            </div>
            <Button size="sm" variant="ghost" onClick={() => set({ cards: value.cards.filter((_, j) => j !== i) })}>Remove card {i + 1}</Button>
          </fieldset>
        ))}
        {value.cards.length < MAX_CARDS ? <div><Button size="sm" onClick={() => set({ cards: [...value.cards, { label: "", balance: null, limit: null, due: null, date: "" }] })}>Add a card</Button></div> : null}
      </div>
    </details>
  );
}

/** What the latest entry carries beyond the score: range, reference, discrepancy and card figures with their dates. */
export function EvidenceSummary({ entry }: { entry: any }) {
  const cards: any[] = Array.isArray(entry?.cards) ? entry.cards : [];
  const has = entry && (entry.evidence_reference || entry.discrepancy || cards.length || (entry.scale_min !== null && entry.scale_min !== undefined && (entry.scale_min !== 300 || entry.scale_max !== 900)));
  if (!has) return null;
  return (
    <div className="mn-stack-sm cr-evidence">
      {entry.scale_min !== null && entry.scale_min !== undefined && (entry.scale_min !== 300 || entry.scale_max !== 900) ? <p className="mn-note-2">Score range you gave: {entry.scale_min} to {entry.scale_max}.</p> : null}
      {entry.evidence_reference ? <p className="mn-note-2">Your reference: {entry.evidence_reference}</p> : null}
      {entry.discrepancy ? (
        <Banner kind="warn" lead="You noted a problem.">
          {entry.discrepancy} {entry.dispute_next_action}{entry.dispute_route ? <> <a href={entry.dispute_route} target="_blank" rel="noopener noreferrer">Bureau dispute page</a>.</> : null}
        </Banner>
      ) : null}
      {cards.length ? (
        <ul className="cr-cards-list" aria-label="Cards you reported">
          {cards.map((c, i) => (
            <li key={i}>
              <strong>{c.label}</strong>
              <span>Balance {c.balance_paise === null ? "unknown" : formatPaise(c.balance_paise, { paise: true })}</span>
              <span>Limit {c.limit_paise === null ? "unknown" : formatPaise(c.limit_paise, { paise: true })}</span>
              <span>{c.utilization_percent === null || c.utilization_percent === undefined ? "Use of limit unknown" : "Using " + Number(c.utilization_percent).toFixed(1) + "% of limit"}</span>
              <small>{c.status === "stale" ? "Out of date" : "You reported this"}, as of {formatDate(c.as_of)}{c.due_date ? ", due " + formatDate(c.due_date) : ""}</small>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

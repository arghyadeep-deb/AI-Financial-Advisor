// Small helpers shared by the money screens (Profile, Credit, Plan, Monthly, Statements). Local to these screens.
import { useEffect, useRef, type ReactNode } from "react";
import { formatPaiseExact } from "../../format";
import "./money.css";

/** Ruled section inside one card: title and a one-line reason on the left, the content on the right. */
export function Section({ id, title, hint, children, stack }: { id: string; title: ReactNode; hint?: ReactNode; children: ReactNode; stack?: boolean }) {
  return (
    <section className={"mn-sec" + (stack ? " mn-sec-stack" : "")} aria-labelledby={id}>
      <div className="mn-sec-head">
        <h2 id={id} className="mn-sec-title">{title}</h2>
        {hint ? <p className="mn-sec-hint">{hint}</p> : null}
      </div>
      <div className="mn-sec-body">{children}</div>
    </section>
  );
}

/** The card that holds ruled sections. Same look as ui Card, no padding of its own. */
export function SectionCard({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={"ui-card mn-card" + (className ? " " + className : "")}>{children}</div>;
}

/** Whole rupees when there are no paise, otherwise exactly what was entered (₹100.01). */
export function declared(paise: unknown): string {
  return formatPaiseExact(paise, { decimals: "auto" });
}

/** Exact bank amounts: always two decimals so columns line up (₹45,000.00). */
export function exact(paise: unknown): string {
  return formatPaiseExact(paise);
}

/** Whole rupees for totals and summary lines (₹42,165); bank rows keep exact(). */
export function whole(paise: unknown): string {
  return formatPaiseExact(paise, { decimals: "none" });
}

/** "Net: INR 85000.00." in a rules-written note, read as "Net: ₹85,000." */
export function readableInr(text: string): string {
  return text.replace(/INR (-?)(\d+)\.(\d{2})/g, (_m, sign: string, r: string, p: string) =>
    whole((sign ? -1 : 1) * (Number(r) * 100 + Number(p))));
}

const ENTRY_CATEGORY: Record<string, string> = {
  unknown: "Not sure yet", income: "Income", purchase: "Purchase", fee: "Bank fee", interest: "Interest", loan_principal: "Loan repayment",
  borrowing: "Borrowed money", investment: "Investment", disposal: "Sale of an asset", withdrawal: "Cash withdrawal", transfer: "Transfer between my own accounts",
  card_settlement: "Card bill payment", refund: "Refund", reimbursement: "Reimbursement", unsplit_debt: "Debt payment (not split)",
};

/** An account entry's category as people read it: "card_settlement" -> "Card bill payment". */
export const entryCategoryLabel = (value: string): string => ENTRY_CATEGORY[value] ?? categoryLabel(String(value || "unknown"));

/** A budget category key as people read it: "dining_out" -> "Dining Out". */
export const categoryLabel = (value: string): string => value.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
export const toPaise = (rupees: number | null): number | null => (rupees === null ? null : Math.round(rupees * 100));
export const fromPaise = (paise: unknown): number | null => (typeof paise === "number" && Number.isFinite(paise) ? paise / 100 : null);

export function todayISO(): string {
  // India's calendar date: the server checks "not in the future" against India's date (Asia/Kolkata),
  // so between midnight and 05:30 IST today is today, not yesterday (the UTC date).
  const d = new Date();
  try {
    const india = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
    if (/^\d{4}-\d{2}-\d{2}$/.test(india)) return india;
  } catch { /* no time-zone data: fall back below */ }
  // Fallback: the earlier of the local and UTC calendar dates, so tomorrow's date is never sent.
  const local = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  const utc = d.toISOString().slice(0, 10);
  return utc < local ? utc : local;
}

/** Calls fn once per mount and ignores results that arrive after unmount. */
export function useIsMounted() {
  const ref = useRef(true);
  useEffect(() => { ref.current = true; return () => { ref.current = false; }; }, []);
  return ref;
}

export function newKey(): string {
  const a = new Uint8Array(12);
  crypto.getRandomValues(a);
  return Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
}

/** Move keyboard focus to the first control with one of these ids that exists. */
export function focusFirst(ids: string[]) {
  for (const id of ids) {
    const el = document.getElementById(id);
    if (el) { el.focus(); return; }
  }
}

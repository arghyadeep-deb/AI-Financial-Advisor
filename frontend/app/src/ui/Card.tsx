import type { ReactNode } from "react";
import { fitClass } from "../format";

export type CardProps = {
  /** Heading text. Rendered as <h2> by default; pass as="h3" inside a section that already has an h2. */
  title?: ReactNode;
  as?: "h2" | "h3";
  /** One link or button at the right of the header. */
  action?: ReactNode;
  /** Remove body padding (for a Ledger or Table that runs edge to edge). */
  flush?: boolean;
  /** Small note row under the body, separated by a rule. */
  footer?: ReactNode;
  id?: string;
  className?: string;
  children?: ReactNode;
};

/** One level only. A card never holds another card: inside use dividers, Ledger rows or tables. */
export function Card({ title, as: H = "h2", action, flush, footer, id, className, children }: CardProps) {
  return (
    <section className={"ui-card" + (className ? " " + className : "")} id={id}>
      {title || action ? (
        <div className="ui-card-head">
          {title ? <H className="ui-card-title">{title}</H> : <span />}
          {action ? <div className="ui-card-action">{action}</div> : null}
        </div>
      ) : null}
      <div className={"ui-card-body" + (flush ? " ui-card-flush" : "")}>{children}</div>
      {footer ? <div className="ui-card-foot">{footer}</div> : null}
    </section>
  );
}

export type StatBlockProps = {
  label: ReactNode;
  /** The figure, already formatted (use format.ts). Newsreader, tabular. */
  value: ReactNode;
  note?: ReactNode;
  /** hero = 48px (the one headline number on a screen); lg = 32px; md = 24px. Default lg. */
  size?: "hero" | "lg" | "md";
  /** Stronger rule above the headline block. */
  strong?: boolean;
  /** Put a StatusDot or StatusLine here under the note. */
  status?: ReactNode;
  className?: string;
};

/** A figure that sits on the page (not in a card) with a rule above it. */
export function StatBlock({ label, value, note, size = "lg", strong, status, className }: StatBlockProps) {
  return (
    <div className={"ui-stat ui-stat-" + size + (strong ? " ui-stat-strong" : "") + (className ? " " + className : "")}>
      <div className="ui-stat-label">{label}</div>
      <div className={"ui-stat-value " + fitClass(value)}>{value}</div>
      {note ? <div className="ui-stat-note">{note}</div> : null}
      {status ? <div className="ui-stat-status">{status}</div> : null}
    </div>
  );
}

export type LedgerRow = {
  label: ReactNode;
  value: ReactNode;
  /** "−" subtracts, "+" adds, "=" is a result line. Leave out for a plain row. */
  op?: "−" | "+" | "=" | "";
  /** sub = a subtotal (stronger rule above); total = the result (rule above, double rule below). */
  kind?: "row" | "sub" | "total";
};

const OP_WORD: Record<string, string> = { "−": "minus", "+": "plus", "=": "equals" };

/** Rows with − / = operators, a subtotal and a total under a double rule. A real table for screen readers. */
export function Ledger({ rows, caption, className }: { rows: LedgerRow[]; caption: string; className?: string }) {
  return (
    <table className={"ui-ledger" + (className ? " " + className : "")}>
      <caption className="sr-only">{caption}</caption>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className={r.kind && r.kind !== "row" ? "ui-ledger-" + r.kind : undefined}>
            <td className="ui-ledger-op">{r.op ? <><span aria-hidden="true">{r.op}</span><span className="sr-only">{OP_WORD[r.op]} </span></> : null}</td>
            <th scope="row" className="ui-ledger-label">{r.label}</th>
            <td className="ui-ledger-value">{r.value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

import type { ReactNode } from "react";
import { formatINR, formatPercent } from "../format";
import { StatusDot, type Status } from "../ui/Status";

export type Tone = "equity" | "debt" | "gold" | "crypto" | "neutral";
const ORDER: Tone[] = ["equity", "debt", "gold", "crypto", "neutral"];

export type StackedItem = {
  label: string;
  /** Rupees (or any positive amount). Shares are computed from these. */
  value: number;
  /** Colour token. Defaults follow the order equity, debt, gold, crypto. */
  tone?: Tone;
  /** Use the backend's share instead of computing one (whole percent shown as given). */
  percent?: number;
};

export type StackedBarProps = {
  items: StackedItem[];
  ariaLabel: string;
  /** Format the amount column (default formatINR). Return null to hide the column. */
  formatAmount?: ((v: number) => string) | null;
  className?: string;
};

/** A 100% bar plus a legend list with percent and amount. Segments grow in from the left (280 ms, 40 ms stagger). */
export function StackedBar({ items, ariaLabel, formatAmount = formatINR, className }: StackedBarProps) {
  const rows = items.map((it, i) => ({ ...it, tone: it.tone ?? ORDER[Math.min(i, ORDER.length - 1)], v: Math.max(0, Number(it.value) || 0) }));
  const total = rows.reduce((a, r) => a + r.v, 0);
  let acc = 0;
  const segs = rows.map((r) => { const pct = total ? (r.v / total) * 100 : 0; const s = { ...r, pct, x: acc }; acc += pct; return s; });
  return (
    <div className={"ch-stack" + (className ? " " + className : "")}>
      <svg className="ch-svg ch-stackbar" width="100%" height="16" role="img" aria-label={ariaLabel}>
        {segs.filter((s) => s.pct > 0).map((s) => (
          <rect key={s.label} x={s.x + "%"} y="0" width={s.pct + "%"} height="16" className={"ch-seg ch-tone-" + s.tone} />
        ))}
      </svg>
      <ul className="ch-legend">
        {segs.map((s) => (
          <li key={s.label} className={"ch-legend-row" + (formatAmount ? "" : " ch-legend-noamt")}>
            <span className={"ch-swatch ch-tone-" + s.tone} aria-hidden="true" />
            <span className="ch-legend-name">{s.label}</span>
            <span className="ch-legend-pct">{s.percent !== undefined ? formatPercent(s.percent) : formatPercent(s.pct)}</span>
            {formatAmount ? <span className="ch-legend-amt">{formatAmount(s.v)}</span> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

export type QuotaMeterProps = {
  value: number;
  total: number;
  /** Format both figures (default formatINR). */
  format?: (v: number) => string;
  /** Text after the figures, e.g. "safe to invest of" is built for you; pass `summary` to replace the whole line. */
  summary?: ReactNode;
  /** Small line under the bar: left caption (default the zero value) and right caption ("₹4,800 stays as buffer"). */
  left?: ReactNode;
  right?: ReactNode;
  ariaLabel?: string;
  className?: string;
};

/** "₹43,200 of ₹48,000 · 90%" with an 8px meter. One accent fill on a quiet track. */
export function QuotaMeter({ value, total, format = formatINR, summary, left, right, ariaLabel, className }: QuotaMeterProps) {
  const pct = total > 0 ? Math.max(0, Math.min(100, (value / total) * 100)) : 0;
  const shown = Math.round(pct);
  return (
    <div className={"ch-quota" + (className ? " " + className : "")}>
      <div className="ch-quota-line">{summary ?? <><strong>{format(value)}</strong> <span className="ch-quota-of">of {format(total)} · {shown}%</span></>}</div>
      <svg className="ch-svg ch-meter" width="100%" height="8" role="img" aria-label={ariaLabel ?? `${format(value)} of ${format(total)}, ${shown} percent`}>
        <rect x="0" y="0" width="100%" height="8" className="ch-track" />
        <rect x="0" y="0" width={pct + "%"} height="8" className="ch-fill ch-fill-accent ch-grow" />
      </svg>
      {left || right ? <div className="ch-quota-foot"><span>{left ?? format(0)}</span><span>{right}</span></div> : null}
    </div>
  );
}

export type TargetBarProps = {
  value: number;
  target: number;
  /** Scale end. Default: the larger of value and target, plus 50%, so the tick is never at the edge. */
  max?: number;
  status?: Status;
  /** "status" colours the fill by status (default); "neutral" uses quiet ink. */
  tone?: "status" | "neutral";
  /** Label under the tick, e.g. "target 20%+" or "target under 36%". */
  targetLabel: string;
  ariaLabel: string;
  className?: string;
};

/** Value against a target on its own scale: a thin bar, a 2px target tick with a label, fill coloured by status. */
export function TargetBar({ value, target, max, status = "neutral", tone = "status", targetLabel, ariaLabel, className }: TargetBarProps) {
  const top = max ?? (Math.max(value, target) * 1.5 || 1);
  const pct = Math.max(0, Math.min(100, (value / top) * 100));
  const tick = Math.max(0, Math.min(100, (target / top) * 100));
  const anchor = tick > 78 ? "end" : tick < 16 ? "start" : "middle";
  return (
    <svg className={"ch-svg ch-target" + (className ? " " + className : "")} width="100%" height="40" role="img" aria-label={ariaLabel}>
      <rect x="0" y="4" width="100%" height="8" className="ch-track" />
      <rect x="0" y="4" width={pct + "%"} height="8" className={"ch-fill ch-grow " + (tone === "neutral" ? "ch-fill-ink" : "ch-fill-" + status)} />
      <rect x={tick + "%"} y="0" width="2" height="16" className="ch-tick" transform="translate(-1 0)" />
      <text x={tick + "%"} y="33" textAnchor={anchor} className="ch-t ch-t-soft">{targetLabel}</text>
    </svg>
  );
}

export type TargetRowProps = TargetBarProps & {
  name: ReactNode;
  /** The value as text, already formatted: "48% of income". */
  valueText: ReactNode;
  /** Status word override (default from status). */
  word?: ReactNode;
};

/** One line of a breakdown: name left, value and status word right, then the TargetBar. Use inside a Card, rows separated by rules. */
export function TargetRow({ name, valueText, word, ...bar }: TargetRowProps) {
  return (
    <div className="ch-trow">
      <div className="ch-trow-top">
        <span className="ch-trow-name">{name}</span>
        <span className="ch-trow-val"><span>{valueText}</span><StatusDot status={bar.status ?? "neutral"}>{word}</StatusDot></span>
      </div>
      <TargetBar {...bar} />
    </div>
  );
}

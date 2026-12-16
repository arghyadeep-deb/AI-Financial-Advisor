// Shared pieces for the four analysis screens (Dashboard, Health, Portfolio, Reports).
// Built here because the foundation does not ship them. Everything reads the real API shapes; nothing is invented.
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Banner, Card, EmptyState, Ledger, LinkButton, SkeletonRows, StatusDot, StatusLine, Table, type LedgerRow, type Status } from "../ui";
import { ProjectionChart, ScoreScale, StackedBar, TargetRow, type StackedItem, type Tone } from "../charts";
import { compactInr, formatINR, formatNumber, formatPaise, formatPaiseExact, formatDate, indianizeText } from "../format";
import { aiFellBack, contributionReason, contributionState, loadLast, loadProfile } from "../lib";
import { loadSnapshot } from "../snapshot";
import { CREDIT_GOOD_FROM, healthRowText } from "./money/creditShown";
import { hasTaxEstimateFigure, taxSavingText } from "./taxSaving";
import "./analysis.css";

/* ---------- loading the saved profile and the last saved analysis ---------- */

export type Saved = { profile: any; last: any };

export function useSaved() {
  const [data, setData] = useState<Saved | null>(null);
  const refresh = useCallback(async () => {
    const [profile, last] = await Promise.all([loadProfile(true), loadLast(true), loadSnapshot()]);
    const next = { profile, last };
    setData((previous) => previous?.last?.stale && !last?.found ? { profile, last: previous.last } : next);
    return next;
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  return { data, refresh };
}

export function LoadingBody() {
  return <div aria-busy="true"><SkeletonRows rows={4} /></div>;
}

/* ---------- text helpers ---------- */

/** Model and rule text: one rupee format, Indian grouping, no "77.0/100" next to a "77". */
export const tidy = (s: unknown): string => indianizeText(String(s ?? "")).replace(/\boutside D05 scope\b/g, "outside what this app covers").replace(/ under D05\b/g, " for now").replace(/\b(\d+(?:\.\d+)?)(?=\s*\/\s*100)/g, (m) => String(Math.round(Number(m))));

export const RISK_LABEL: Record<string, string> = { low: "Low", moderate: "Moderate", high: "High", very_high: "Very high" };
export const HORIZON_LABEL: Record<string, string> = { short: "Short (under 3 years)", medium: "Medium (3 to 7 years)", long: "Long (7+ years)" };
export const HORIZON_WORD: Record<string, string> = { short: "short", medium: "medium", long: "long" };

// "aim for Switch to direct plans" reads wrong: lower the first letter unless it starts an acronym.
const midSentence = (v: unknown): string => {
  const t = String(v).trim();
  // "Rs 2,099" is an amount, not a word: lowering it gave "rs 2,099", which the rupee format then missed.
  if (/^Rs\.?\s?\d/.test(t)) return t;
  return /^[A-Z][a-z]/.test(t) ? t[0].toLowerCase() + t.slice(1) : t;
};

const STEP_THEMES: [string, RegExp][] = [
  ["emergency", /\b(emergency|reserve|rainy[- ]day)\b/i],
  ["deficit", /\b(monthly gap|shortfall|deficit|exceed)\b/i],
  ["debt", /\b(emi|loan|debt)\b/i],
  ["invest", /\b(sip|invest(ing|ment)?|safe to invest)\b/i],
  ["insurance", /\b(insurance|cover|term plan)\b/i],
  ["spending", /\b(subscriptions?|spending|expenses?|budget|fees)\b/i],
  ["credit", /\b(credit score|credit report|cibil)\b/i],
  ["goals", /\bgoals?\b/i],
];

/** One theme per step (the theme named first), so the same advice is not listed twice in other words. */
export const stepTheme = (text: string): string => {
  let best: [number, string] | null = null;
  for (const [name, rx] of STEP_THEMES) {
    const m = rx.exec(text);
    if (m && (best === null || m.index < best[0])) best = [m.index, name];
  }
  return best ? best[1] : text.toLowerCase().replace(/[^a-z]+/g, " ").trim().slice(0, 40);
};

/** Keeps the first step of each theme, in order. */
export const uniqueSteps = (texts: string[]): string[] => {
  const seen = new Set<string>();
  return texts.filter((t) => {
    const k = stepTheme(t);
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
};

const PROJECTION_INPUT: Record<string, string> = {
  retirement_age: "the age you plan to retire", retirement_monthly_expenses: "your monthly spending in retirement",
  inflation_rate: "an inflation rate", withdrawal_rate: "how much you'd withdraw each year", projection_annual_return: "an expected yearly return",
};

/** The one standard market-risk line (older saved results had a stocks-only version). */
const MARKET_RISK = "Mutual fund and stock investments are subject to market risks. Read all scheme-related documents carefully before investing.";

export const textOf = (x: unknown): string => {
  if (typeof x === "string") return tidy(x);
  if (x && typeof x === "object") {
    const o = x as Record<string, unknown>;
    if (typeof o.area === "string") {
      // A saving opportunity or improvement area: what it is, where you are, where to aim, how (as in the PDF).
      const now = o.current ?? o.current_state;
      const aim = o.target ?? o.optimized_state;
      const steps = ((o.action_steps ?? o.steps) as unknown[] | undefined || []).filter((s) => typeof s === "string" && s).map((s) => String(s).replace(/\.$/, ""));
      return tidy(o.area + (now ? ": now " + midSentence(now) : "") + (aim ? "; aim for " + midSentence(aim) : "") + "." + (steps.length ? " " + steps.join(". ") + "." : ""));
    }
    const t = o.title ?? o.action ?? o.text ?? o.description;
    if (typeof t === "string") return tidy(t);
    return tidy(JSON.stringify(x));
  }
  return "";
};

export function TextList({ items, className }: { items: unknown[] | null | undefined; className?: string }) {
  const xs = (items || []).map(textOf).filter(Boolean);
  if (!xs.length) return null;
  return <ul className={"an-list" + (className ? " " + className : "")}>{xs.map((t, i) => <li key={i}>{t}</li>)}</ul>;
}

export function Disclaimer() {
  return <p className="an-disclaimer">Educational estimates from the information you entered. Not licensed investment, tax or credit advice.</p>;
}

export function ProfileMissing({ text = "Complete your profile first." }: { text?: string }) {
  return (
    <EmptyState title="Add your profile first" illustration="ledger" actions={<LinkButton variant="primary" href="#/profile">Go to profile</LinkButton>}>
      <p>{text} We calculate nothing until we have your income, expenses and debts. We never guess missing numbers.</p>
    </EmptyState>
  );
}

/* ---------- run status: one quiet line, plus banners only for what needs action ---------- */

export function partlyLine(resp: any): ReactNode {
  if (aiFellBack(resp)) return <StatusLine title="AI explanation unavailable or incomplete.">Fixed rules calculate the numbers shown.</StatusLine>;
  return undefined;
}

export function RunBanners({ resp, sectionStatus, onRefresh, refreshing }: { resp: any; sectionStatus?: any; onRefresh?: () => void; refreshing?: boolean }) {
  if (!resp) return null;
  const st = resp.status;
  const incomplete = Object.entries(sectionStatus || resp.section_status || {})
    .filter(([k, v]: [string, any]) => k !== "_meta" && v && v.status && v.status !== "complete");
  const items: ReactNode[] = [];
  if (resp.is_scenario) items.push(<Banner key="s" kind="info" lead="What-if result.">Calculated from the values you typed. Your saved profile and saved results are unchanged.</Banner>);
  if (resp.stale) items.push(<Banner key="o" kind="warn" lead="Out of date." action={onRefresh ? <button type="button" className="ui-btn ui-btn-ghost ui-btn-sm" disabled={refreshing} onClick={onRefresh}>Run it again</button> : <a href="#/dashboard">Go to dashboard</a>}>Your profile changed after this analysis. Run it again to refresh.</Banner>);
  if (st === "failed") items.push(<Banner key="f" kind="bad" lead="Analysis failed.">Please try again.</Banner>);
  if (incomplete.length && st !== "degraded" && st !== "partial") {
    items.push(<Banner key="i" kind="warn">Some sections are not complete: {incomplete.map(([k]) => k).join(", ")}.</Banner>);
  }
  if (!items.length) return null;
  return <div className="an-banners">{items}</div>;
}

export function NothingToInvest({ snap, reason }: { snap: any; reason?: string }) {
  const unknown = contributionState(snap) === "unknown";
  if (unknown) {
    return (
      <Banner kind="info" lead="We can't work out a safe amount yet." action={<a href="#/profile">Open profile</a>}>
        {tidy(snap?.contribution_reason || reason || contributionReason(snap))}
      </Banner>
    );
  }
  return (
    <Banner kind="info" lead="Nothing to invest each month right now.">
      Your current numbers leave no money to invest, so no allocation, projection or card recommendation is shown. {snap?.shortfall_paise > 0 ? "Close the gap first, then re-run the analysis." : "Review the cash-flow details, then re-run the analysis when they change."}
      {reason ? " " + tidy(reason) : ""}
    </Banner>
  );
}

/* ---------- two sources disagree: both values side by side, never added together ---------- */

const CONFLICT_METRIC: Record<string, string> = { income_paise: "Income", expenses_paise: "Spending" };
const monthName = (period: unknown): string => {
  const m = typeof period === "string" ? /^(\d{4})-(\d{2})$/.exec(period) : null;
  return m ? new Date(Number(m[1]), Number(m[2]) - 1, 1).toLocaleDateString("en-IN", { month: "long", year: "numeric" }) : "";
};

/** One compact notice per figure whose declared value and account-entry value differ. */
export function SourceConflicts({ snap }: { snap: any }) {
  const rows = (Array.isArray(snap?.source_conflicts) ? snap.source_conflicts : []).filter((r: any) => r && r.conflict === true && CONFLICT_METRIC[r.metric]);
  if (!rows.length) return null;
  return (
    <div className="an-banners">
      {rows.map((r: any) => {
        const month = monthName(r.period);
        const used = r.used_source === "ledger" ? "your account entries" : "the figure you declared";
        return (
          <Banner key={r.metric} kind="warn" lead={`${CONFLICT_METRIC[r.metric]} differs between two sources.`}>
            You declared {formatPaiseExact(r.profile_paise, { decimals: "none", missing: "unknown" })}; your account entries{month ? ` for ${month}` : ""} show {formatPaiseExact(r.ledger_paise, { decimals: "none", missing: "unknown" })}. We use {used}. The two are never added together.
          </Banner>
        );
      })}
    </div>
  );
}

/* ---------- the cash-flow ledger: only rows the API provides ---------- */

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

/** Display rupees from canonical integer paise. A stored result never fills an unknown snapshot. */
export function safeAmount(snap: any, _inv?: any): number | null {
  const amount = snap?.available_contribution_paise;
  // Whole rupees, cut down (never rounded up past what is safe): the same figure Goals and the chat show.
  return Number.isSafeInteger(amount) && amount >= 0 ? (amount - (amount % 100)) / 100 : null;
}

export function ledgerRows(snap: any): LedgerRow[] {
  const rows: LedgerRow[] = [];
  if (!snap) return rows;
  if (isNum(snap.income_paise)) rows.push({ label: "Income", value: formatPaise(snap.income_paise) });
  if (isNum(snap.expenses_paise)) rows.push({ op: "−", label: "Expenses", value: formatPaise(snap.expenses_paise) });
  if (isNum(snap.monthly_debt_payment_paise) && snap.monthly_debt_payment_paise > 0) rows.push({ op: "−", label: "Debt payments (declared EMIs)", value: formatPaise(snap.monthly_debt_payment_paise) });
  if (isNum(snap.reserve_funding_paise) && snap.reserve_funding_paise > 0) rows.push({ op: "−", label: "Emergency top-up (gap ÷ 12 months)", value: formatPaise(snap.reserve_funding_paise) });
  const flow = snap.flow_capacity_paise;
  if (isNum(flow)) {
    rows.push({ op: "=", label: "Left after debt payments and top-up", value: formatPaise(flow), kind: "sub" });
    // The safe amount is shown in whole rupees cut down (see safeAmount), so the buffer row keeps the paise and the rows add up.
    const avail = isNum(snap.available_contribution_paise) ? snap.available_contribution_paise - (snap.available_contribution_paise % 100) : null;
    if (isNum(avail) && flow > 0 && flow - avail > 0) rows.push({ op: "−", label: "Kept back as buffer", value: formatPaise(flow - avail) });
  }
  if (isNum(snap.available_contribution_paise)) rows.push({ op: "=", label: "Estimated amount left", value: formatPaise(snap.available_contribution_paise - (snap.available_contribution_paise % 100)), kind: "total" });
  return rows;
}

export function CashLedger({ snap }: { snap: any }) {
  const rows = ledgerRows(snap);
  if (rows.length < 2) return null;
  return <Ledger rows={rows} caption="How the safe amount is worked out" className="an-ledger" />;
}

/* ---------- health ---------- */

export const COMPONENT_LABEL: Record<string, string> = { savings_rate: "Savings rate", emergency_fund: "Emergency fund", debt_ratio: "EMIs vs income", investment_rate: "Investments so far", credit_score: "Credit score" };
const num = (s: unknown): number | null => {
  const m = String(s ?? "").replace(/,/g, "").match(/-?\d+(\.\d+)?/);
  return m ? Number(m[0]) : null;
};

export type CompRow = { key: string; label: string; unknown: boolean; pct: number; status: Status; word: string; value: string; benchmark: string; v: number | null; t: number | null; max?: number };

export function componentRows(hl: any): CompRow[] {
  return Object.entries(hl?.components || {}).map(([key, c]: [string, any]) => {
    const unknown = c.value === "unknown" || c.score === null || c.score === undefined;
    const pct = !unknown && c.max ? (c.score / c.max) * 100 : 0;
    const status: Status = unknown ? "neutral" : pct < 40 ? "bad" : pct < 70 ? "close" : "ok";
    const word = unknown ? "Not provided" : pct < 40 ? "Needs work" : pct < 70 ? "Close" : "On track";
    // Credit: show its band and the 750 "good" line the Credit page and the chat use, not 800 (that only earns full points).
    const credit = key === "credit_score" && !unknown ? healthRowText(num(c.value)) : null;
    const value = unknown ? "" : credit ? credit.value : tidy(c.value);
    const benchmark = credit ? credit.benchmark : key === "credit_score" ? `${CREDIT_GOOD_FROM}+, the Good band` : tidy(c.benchmark ?? "");
    const percent = /%/.test(String(c.value)) || /%/.test(String(c.benchmark));
    return { key, label: COMPONENT_LABEL[key] || key, unknown, pct, status, word, value, benchmark, v: unknown ? null : num(c.value), t: credit ? credit.target : num(c.benchmark), max: key === "credit_score" ? 900 : percent ? 100 : undefined };
  });
}

/** The weakest known part of the score, if it is not on track. */
export function weakest(rows: CompRow[]): CompRow | null {
  const known = rows.filter((r) => !r.unknown);
  if (!known.length) return null;
  const w = known.reduce((a, b) => (b.pct < a.pct ? b : a));
  return w.pct < 70 ? w : null;
}

export function ScoreCard({ hl, dateText }: { hl: any; dateText?: string }) {
  const known = typeof hl.overall_score === "number";
  const rows = componentRows(hl);
  const w = weakest(rows);
  const headline = !known ? "We don't have enough information for a score yet." : w ? `${w.label} is what holds your score back.` : "Every part of your score is on track.";
  const sub = !known ? "Add the missing details to your profile and run the analysis again." : w ? `${w.label} is ${w.value} today. The target is ${w.benchmark}.` : null;
  return (
    <section className="ui-card an-score" aria-label="Health score">
      <div className="ui-card-body an-score-body">
        <div className="an-score-fig">
          <div className="an-score-label">{dateText ? `Health score, ${dateText}` : "Health score"}</div>
          {known ? (
            <div className="an-score-num"><span className="an-score-big">{formatNumber(hl.overall_score)}</span><span className="an-score-of">/ 100</span><span className="an-score-grade" aria-label={"Grade " + (hl.grade || "not available")}>{hl.grade || "N/A"}</span></div>
          ) : <div className="an-score-num"><span className="an-score-na">Not enough information</span></div>}
        </div>
        <div className="an-score-side">
          <h2 className="an-score-head">{headline}</h2>
          {sub ? <p className="an-score-sub">{sub}</p> : null}
          <ScoreScale score={known ? hl.overall_score : null} grade={hl.grade} />
        </div>
      </div>
    </section>
  );
}

export function BreakdownCard({ hl, hint = "The tick on each bar marks the target." }: { hl: any; hint?: string }) {
  const rows = componentRows(hl);
  if (!rows.length) return null;
  return (
    <Card title="What makes up the score">
      <p className="an-card-sub">{hint}</p>
      <div className="an-trows">
        {rows.map((r) => r.unknown ? (
          <div className="ch-trow" key={r.key}>
            <div className="ch-trow-top">
              <span className="ch-trow-name">{r.label}</span>
              <span className="ch-trow-val"><span>—</span><StatusDot status="neutral" /></span>
            </div>
            <p className="an-unknown">Add this to include it in your score.{r.benchmark ? ` Target ${r.benchmark}.` : ""}</p>
          </div>
        ) : r.v !== null && r.t !== null ? (
          <TargetRow key={r.key} name={r.label} valueText={r.value} status={r.status} word={r.word} value={r.v} target={r.t} max={r.max}
            targetLabel={"target " + r.benchmark} ariaLabel={`${r.label}: ${r.value}. Target ${r.benchmark}. ${r.word}.`} />
        ) : (
          <div className="ch-trow" key={r.key}>
            <div className="ch-trow-top">
              <span className="ch-trow-name">{r.label}</span>
              <span className="ch-trow-val"><span>{r.value}</span><StatusDot status={r.status}>{r.word}</StatusDot></span>
            </div>
            <p className="an-unknown">Target {r.benchmark}</p>
          </div>
        ))}
      </div>
    </Card>
  );
}

export function StandCard({ hl }: { hl: any }) {
  const strengths: string[] = (hl.strengths || []).map(textOf).filter(Boolean);
  const imp: any[] = hl.improvement_areas || [];
  if (!strengths.length && !imp.length) return null;
  return (
    <Card title="Where you stand">
      <div className="an-stand">
        {strengths.length ? (
          <div className="an-stand-col">
            <h3>Strengths</h3>
            <ul className="an-marked">{strengths.map((s, i) => <li key={i}><span className="ui-dot ui-dot-ok" aria-hidden="true" />{s}</li>)}</ul>
          </div>
        ) : null}
        {imp.length ? (
          <div className="an-stand-col">
            <h3>To improve</h3>
            {imp.map((a, i) => (
              <div className="an-improve" key={i}>
                <div className="an-improve-title">{tidy(a.area || "")}</div>
                <p className="an-improve-now">Now {tidy(a.current || "—")}, target {tidy(a.target || "—")}.</p>
                <TextList items={a.action_steps} />
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </Card>
  );
}

export function WarningsCard({ hl }: { hl: any }) {
  const ws: any[] = hl.detailed_warnings || [];
  if (!ws.length) return null;
  return (
    <Card title="Warnings">
      <div className="an-warns">
        {ws.map((w, i) => (
          <details key={i} className="an-warn">
            <summary>
              <StatusDot status={w.severity === "high" ? "bad" : w.severity === "medium" ? "warn" : "neutral"}>{w.severity ? String(w.severity)[0].toUpperCase() + String(w.severity).slice(1) : "Info"}</StatusDot>
              <span className="an-warn-title">{tidy(w.title || "Warning")}</span>
            </summary>
            <div className="an-warn-body">
              {w.summary ? <p>{tidy(w.summary)}</p> : null}
              {w.detail ? <p className="an-muted">{tidy(w.detail)}</p> : null}
              {w.impact ? <p className="an-muted">Impact: {tidy(w.impact)}</p> : null}
              <TextList items={w.action_steps} />
              {w.timeline ? <p className="an-small an-muted">Timeline: {tidy(w.timeline)}</p> : null}
            </div>
          </details>
        ))}
      </div>
    </Card>
  );
}

export function BudgetCard({ hl }: { hl: any }) {
  const b = hl.monthly_budget_suggestion;
  if (!b || !(b.needs || b.wants || b.savings_investments)) return null;
  return (
    <Card title="Suggested monthly budget">
      <Ledger className="an-ledger-plain" caption="Suggested monthly budget" rows={[
        { label: "Needs", value: formatINR(b.needs) },
        { label: "Wants", value: formatINR(b.wants) },
        { label: "Savings and investing", value: formatINR(b.savings_investments) },
      ]} />
      {b.note ? <p className="an-card-sub an-gap">{tidy(b.note)}</p> : null}
    </Card>
  );
}

export function ActionsCard({ items, title = "Priority actions" }: { items: unknown[] | null | undefined; title?: string }) {
  const xs = (items || []).map(textOf).filter(Boolean);
  if (!xs.length) return null;
  return (
    <Card title={title}>
      <ol className="an-steps">{xs.map((t, i) => <li key={i}><span className="an-step-n">{i + 1}</span><span>{t}</span></li>)}</ol>
    </Card>
  );
}

/** Everything a saved health result has, in order. `between` sits after the breakdown (the what-if card on the Health screen). */
export function HealthResults({ hl, dateText, between, suppressAdvice = false }: { hl: any; dateText?: string; between?: ReactNode; suppressAdvice?: boolean }) {
  return (
    <>
      <ScoreCard hl={hl} dateText={dateText} />
      <BreakdownCard hl={hl} />
      <Card title="How calculated"><p>The score combines the available components shown above using the application's rules. Missing details are marked as not provided. Targets are rule benchmarks, not validated guarantees or personal advice; the score does not capture every aspect of financial health.</p></Card>
      {between}
      {!suppressAdvice ? <><StandCard hl={hl} /><WarningsCard hl={hl} /><BudgetCard hl={hl} /><ActionsCard items={hl.priority_actions} /></> : null}
    </>
  );
}

/* ---------- investment ---------- */

const TONES: Tone[] = ["equity", "debt", "gold", "neutral"];
const ALLOC_ORDER = ["equity", "debt", "gold", "cash"];

/** Backend percentages of the safe amount. Amounts are those percentages applied to the one safe figure. */
function rupeesToPaise(value: unknown): bigint | null {
  if (value === null || value === undefined) return null;
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(String(value));
  return match ? BigInt(match[1]) * 100n + BigInt((match[2] || "").padEnd(2, "0")) : null;
}

export function splitItems(alloc: Record<string, number> | undefined, safe: number | null): StackedItem[] {
  if (Object.keys(alloc || {}).some((key) => key.toLowerCase() === "crypto")) return [];
  const entries = Object.entries(alloc || {}).filter(([, v]) => Number.isFinite(Number(v)) && Number(v) >= 0);
  entries.sort((a, b) => {
    const ia = ALLOC_ORDER.indexOf(a[0].toLowerCase()), ib = ALLOC_ORDER.indexOf(b[0].toLowerCase());
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
  });
  // Apportion integer paise by largest remainder, preserving the displayed total.
  const paise = rupeesToPaise(safe);
  const weights = entries.map(([, v]) => {
    const parts = String(v).split(".");
    return BigInt(parts[0] + (parts[1] || "").padEnd(6, "0").slice(0, 6));
  });
  const denominator = weights.reduce((a, b) => a + b, 0n);
  const shares = paise !== null && denominator > 0n ? weights.map((w) => paise * w / denominator) : [];
  if (shares.length && paise !== null) {
    const order = weights.map((w, i) => ({ i, remainder: paise * w % denominator })).sort((a, b) => a.remainder === b.remainder ? a.i - b.i : a.remainder > b.remainder ? -1 : 1);
    const remaining = Number(paise - shares.reduce((a, b) => a + b, 0n));
    for (let i = 0; i < remaining; i++) shares[order[i].i]++;
  }
  return entries.map(([k, v], index) => {
    const i = ALLOC_ORDER.indexOf(k.toLowerCase());
    const pct = Number(v);
    return { label: k[0].toUpperCase() + k.slice(1), value: safe !== null && shares.length ? Number(shares[index]) / 100 : pct, percent: pct, tone: i >= 0 ? TONES[i] : "neutral" };
  });
}

export function SplitBlock({ inv, safe }: { inv: any; safe: number | null }) {
  const items = splitItems(inv?.portfolio_allocation, safe);
  if (!items.length) return null;
  const label = "Suggested split: " + items.map((i) => `${i.label} ${Math.round(i.percent ?? 0)} percent`).join(", ");
  return <StackedBar items={items} ariaLabel={label} formatAmount={safe !== null ? formatINR : null} />;
}

export function ProjectionUnavailable({ sim }: { sim: any }) {
  const projection = sim?.projection || {};
  const missing = Array.isArray(projection.missing_inputs) ? projection.missing_inputs.filter((item: unknown) => typeof item === "string") : [];
  // Plain names; the internal assumptions-version field is not something a person supplies.
  const shownMissing = missing.filter((m: string) => m !== "projection_assumption_version").map((m: string) => PROJECTION_INPUT[m] ?? m.replace(/_/g, " "));
  return <div><p>Projection not available. {tidy(projection.reason || "More information is needed.")}</p>{shownMissing.length ? <p>It would need: {shownMissing.join(", ")}.</p> : null}</div>;
}

export function ProjectionBlock({ sim, start, hideTable }: { sim: any; start?: number; hideTable?: boolean }) {
  if (sim?.projection?.status === "unavailable") return <ProjectionUnavailable sim={sim} />;
  const ct = sim?.current_trajectory, ot = sim?.optimized_trajectory;
  if (!ot) return null;
  const yrs: [number, string][] = [[5, "corpus_5yr"], [10, "corpus_10yr"], [20, "corpus_20yr"]];
  const pts = (t: any) => yrs.filter(([, k]) => isNum(Number(t?.[k])) && t?.[k] !== null && t?.[k] !== undefined).map(([year, k]) => ({ year, value: Number(t[k]) }));
  const plan = pts(ot), current = ct ? pts(ct) : [];
  if (!plan.length) return null;
  const assumed = [ot.annual_return_assumed ? `${ot.annual_return_assumed} a year with this plan` : "", ct?.annual_return_assumed ? `${ct.annual_return_assumed} on the current path` : ""].filter(Boolean).join(", ");
  const caption = <>Projection, not a promise.{assumed ? ` Assumes ${assumed}.` : ""} {tidy(sim.projection_label || "")}</>;
  const rows = yrs.map(([y, k]) => ({ y, cur: ct ? Number(ct[k]) : NaN, plan: Number(ot[k]) })).filter((r) => Number.isFinite(r.plan));
  return (
    <>
      <ProjectionChart plan={plan} current={current} start={start ?? 0} planLabel="With this plan" currentLabel="Current path" caption={caption} />
      {!hideTable && current.length ? (
        <Table captionHidden caption="Projected balance by horizon" bare minWidth={420} className="an-proj-table"
          getKey={(r) => r.y}
          columns={[
            { key: "y", header: "In", rowHeader: true, render: (r) => `${r.y} years` },
            { key: "cur", header: "Current path", align: "right", render: (r) => compactInr(r.cur) },
            { key: "plan", header: "With this plan", align: "right", render: (r) => compactInr(r.plan) },
            { key: "diff", header: "Difference", align: "right", render: (r) => (Number.isFinite(r.cur) ? (r.plan - r.cur >= 0 ? "+" : "") + compactInr(r.plan - r.cur) : "—") },
          ]}
          rows={rows} />
      ) : null}
    </>
  );
}

export function SipTable({ inv, safe }: { inv: any; safe: number | null }) {
  const sip: any[] = inv?.monthly_sip_plan || [];
  if (!sip.length) return null;
  const amounts = sip.map((s) => rupeesToPaise(s.monthly_amount));
  const totalPaise = amounts.every((amount) => amount !== null) ? amounts.reduce<bigint>((a, amount) => a + (amount ?? 0n), 0n) : null;
  const total = totalPaise === null ? null : Number(totalPaise) / 100;
  const off = totalPaise !== null && safe !== null && totalPaise !== rupeesToPaise(safe);
  return (
    <Card title="Monthly SIP breakdown" flush
      footer={off ? <>The rows add up to {formatINR(total, { paise: true })}, which differs from {formatINR(safe, { paise: true })}.</> : undefined}>
      <Table captionHidden caption="Monthly SIP breakdown" bare minWidth={640} getKey={(_s, i) => i}
        columns={[
          { key: "instrument", header: "Instrument", rowHeader: true, render: (s: any) => tidy(s.instrument) },
          { key: "category", header: "Category", render: (s: any) => tidy(s.category) },
          { key: "amount", header: "Per month", align: "right", render: (s: any) => formatINR(s.monthly_amount) },
          { key: "why", header: "Why", render: (s: any) => <span className="an-muted">{tidy(s.rationale || "")}</span> },
        ]}
        rows={sip} total={{ instrument: "Total", amount: total === null ? "Not available" : formatINR(total, { paise: true }) }} />
    </Card>
  );
}

/** The investment result in order: split, SIP table, one-time suggestions, emergency fund, tax saving, key advice. */
export function InvestmentResults({ inv, snap, sim, start, headline, taxEstimate }: { inv: any; snap: any; sim?: any; start?: number; headline?: ReactNode; taxEstimate?: any }) {
  const none = contributionState(snap) !== "available";
  const withheld = Object.keys(inv.portfolio_allocation || {}).some((key) => key.toLowerCase() === "crypto");
  const contrib = inv.contribution || {};
  const safe = safeAmount(snap, inv);
  const em = inv.emergency_fund_status;
  const tax = inv.tax_saving_plan || {};
  const lump: any[] = inv.lumpsum_suggestions || [];
  const gated = inv.allocation_status?.status === "gated" ? String(inv.allocation_status.reason || "") : "";
  // Horizon, risk and tax-regime rules the split follows (from the server), shown so no advice reads as contradicting them.
  const notes: string[] = Array.isArray(inv.plan_notes) ? inv.plan_notes.filter((n: unknown) => typeof n === "string" && n) : [];
  // The saved Tax (preview) estimate says the new regime is lower: no 80C deduction applies, same wording as the Tax tab.
  const newRegime = !!taxEstimate && taxEstimate.status === "estimate" && taxEstimate.lower_regime === "new";
  const planUsesTaxProducts = (inv.monthly_sip_plan || []).some((r: any) => /elss|tax[- ]sav/i.test(`${r?.instrument || ""} ${r?.category || ""}`));
  return (
    <>
      {headline}
      {none ? (
        <NothingToInvest snap={snap} reason={contrib.reason} />
      ) : withheld ? (
        <Banner kind="info">This older allocation is unavailable under the current scope. Run the analysis again.</Banner>
      ) : (
        <>
          {gated ? <Banner kind="info">{tidy(gated)}</Banner> : null}
          {notes.length && !gated ? <Card title="Why the split looks like this"><TextList items={notes.map((n) => tidy(n))} /></Card> : null}
          {splitCard(inv, safe)}
          <SipTable inv={inv} safe={safe} />
          {lump.length ? <Card title="One-time suggestions"><TextList items={lump.map((l) => `${l.instrument}: ${formatINR(l.amount)}. ${l.rationale || ""}`)} /></Card> : null}
          {false && sim?.optimized_trajectory ? (
            <Card title="Where this could lead">
              <p className="an-card-sub">The plan against what your current path gives. Projection, not a promise.</p>
              <ProjectionBlock sim={sim} start={start} />
            </Card>
          ) : null}
        </>
      )}
      {em ? (
        <Card title="Emergency fund">
          <p>{em.current_months ?? "—"} of {em.target_months ?? "—"} months. {!none ? tidy(em.action || "") : ""}</p>
        </Card>
      ) : null}
      {!none ? <Card title="Tax saving">
        {tax.status === "unavailable" && hasTaxEstimateFigure(taxEstimate)
          ? <p>Estimated annual tax saved: {taxSavingText(null, taxEstimate, true)}</p>
          : tax.status === "unavailable"
          ? <p className="an-muted">Not available: {tidy(tax.reason || "tax figures need details we do not have yet.")} We don't guess a saving.</p>
          : tax.total_tax_saved_annually === null || tax.total_tax_saved_annually === undefined
            ? <p className="an-muted">Not available. Tax figures need details we do not have yet.</p>
            : <p>Estimated annual tax saved: {formatINR(tax.total_tax_saved_annually)}</p>}
        {newRegime ? <p>Your Tax tab estimate says the new regime is lower. The new regime gives no 80C or 80CCD(1B) deduction, so ELSS, PPF and NPS are not suggested here to save tax.{planUsesTaxProducts ? " This plan was made before that estimate; run it again to drop the tax-saving fund." : ""}</p> : null}
      </Card> : null}
      {!none && !withheld && !gated && inv.key_advice ? <Card title="Key advice"><p>{tidy(inv.key_advice)}</p></Card> : null}
      {!none && inv.disclaimer ? <p className="an-disclaimer">{/market risk/i.test(String(inv.disclaimer)) ? MARKET_RISK : tidy(inv.disclaimer)}</p> : null}
    </>
  );
}

function splitCard(inv: any, safe: number | null) {
  if (!Object.keys(inv?.portfolio_allocation || {}).length) return null;
  return (
    <Card title={safe !== null ? `Suggested split of ${formatINR(safe)}` : "Suggested split"}>
      <p className="an-card-sub">Set by fixed rules from your risk comfort and horizon.</p>
      <SplitBlock inv={inv} safe={safe} />
    </Card>
  );
}

export { formatDate };

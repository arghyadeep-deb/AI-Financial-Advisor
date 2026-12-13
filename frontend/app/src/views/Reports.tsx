import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { api, contributionState } from "../lib";
import { fetchBlob } from "../legacy/api.js";
import { Button, Card, EmptyState, Ledger, LinkButton, PageHeader, toast } from "../ui";
import { TaxTab } from "./reports/TaxTab";
import { formatDate, formatINR, formatPaise } from "../format";
import {
  Disclaimer, SourceConflicts, HealthResults, InvestmentResults, LoadingBody, NothingToInvest, ProfileMissing, ProjectionBlock, ProjectionUnavailable, RunBanners, TextList, partlyLine, safeAmount, textOf, tidy, useSaved,
} from "./analysisShared";
import "./reports.css";

const BASE_TABS = ["Summary", "Health", "Investment", "Optimizer", "Projection"] as const;
type Tab = (typeof BASE_TABS)[number] | "Tax";
const TAB_LABEL: Record<Tab, string> = { Summary: "Summary", Health: "Financial health", Investment: "Investment plan", Optimizer: "Ways to improve", Projection: "Growth outlook", Tax: "Tax (preview)" };

/** Pilot preview features: the server says "disabled" (or 404s) unless PILOT_PREVIEW_FEATURES is on. */
function useCapability(path: string): boolean {
  const [on, setOn] = useState(false);
  useEffect(() => {
    let live = true;
    void api(path).then((r) => { if (live) setOn(r.ok && !!r.data && r.data.state !== "disabled"); });
    return () => { live = false; };
  }, [path]);
  return on;
}

/** The saved Tax (preview) estimate, when the tab is on and an estimate was saved; null otherwise. */
function useTaxEstimate(on: boolean): any {
  const [est, setEst] = useState<any>(null);
  useEffect(() => {
    if (!on) { setEst(null); return; }
    let live = true;
    void api("/tax-suggestions").then((r) => { if (live) setEst(r.ok && r.data?.state === "data" ? r.data.estimate : null); });
    return () => { live = false; };
  }, [on]);
  return est;
}

/** Summary's tax line: the analysis figure when it has one, else the saving from picking the lower regime in the Tax tab. */
export function taxSavingText(saved: unknown, est: any, taxOn: boolean): string {
  if (saved !== null && saved !== undefined) return formatINR(saved);
  if (est && est.status === "estimate") {
    const diff = Number(est.difference_old_minus_new_paise);
    if (est.lower_regime === "same" || diff === 0) return "₹0: both regimes come to about the same (Tax tab estimate)";
    if (Number.isFinite(diff)) return formatPaise(Math.abs(diff)) + " a year by choosing the " + (est.lower_regime === "old" ? "old" : "new") + " regime (Tax tab estimate)";
  }
  if (est && est.status === "outside_scope") return "Not available: outside what the tax estimate covers";
  return taxOn ? "Not worked out yet: fill in the Tax (preview) tab" : "Not available";
}

const none = (what: string) => <EmptyState title={`No ${what} yet`} framed><p>This part was not part of your last saved analysis. Run a full analysis from the dashboard to fill it in.</p></EmptyState>;

export function Reports() {
  const { data } = useSaved();
  const [tab, setTab] = useState<Tab>("Summary");
  const refs = useRef<Record<string, HTMLButtonElement | null>>({});
  const taxOn = useCapability("/capabilities/tax-suggestions");
  const exportOn = useCapability("/capabilities/analysis-export");
  const taxEstimate = useTaxEstimate(taxOn && tab === "Summary");
  const TABS: readonly Tab[] = taxOn ? [...BASE_TABS, "Tax"] : BASE_TABS;

  const sub = "Your latest saved results, grouped by topic.";
  if (!data) return <><PageHeader title="Reports" /><LoadingBody /></>;
  const { profile, last } = data;
  if (!profile) return <><PageHeader title="Reports" subtitle={sub} /><ProfileMissing /></>;
  if (!last.found) {
    return (
      <>
        <PageHeader title="Reports" subtitle={sub} />
        <EmptyState title="No saved analysis yet" illustration="ledger" actions={<LinkButton variant="primary" href="#/dashboard">Run one from the dashboard</LinkButton>}>
          <p>Reports show the results of your last saved analysis, one tab per area. There is nothing to show until you run one.</p>
        </EmptyState>
      </>
    );
  }

  const res = last.results || {};
  const snap = last.snapshot || {};
  const nothing = contributionState(snap) !== "available";
  const ranOn = last.completed_at ? formatDate(last.completed_at) : "";

  function onKey(e: KeyboardEvent<HTMLButtonElement>, i: number) {
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (e.key === "Home" || e.key === "End") {
      e.preventDefault();
      const t = e.key === "Home" ? TABS[0] : TABS[TABS.length - 1];
      setTab(t); refs.current[t]?.focus();
    } else if (d) {
      e.preventDefault();
      const t = TABS[(i + d + TABS.length) % TABS.length];
      setTab(t); refs.current[t]?.focus();
    }
  }

  let panel: ReactNode;
  if (tab === "Summary") panel = <SummaryTab s={res.summary} snap={snap} nothing={nothing} taxText={taxSavingText(res.summary?.key_numbers?.annual_tax_saving, taxEstimate, taxOn)} />;
  else if (tab === "Health") panel = res.health ? <div className="an-stack"><HealthResults hl={res.health} dateText={ranOn || undefined} suppressAdvice={nothing} /></div> : none("health result");
  else if (tab === "Investment") panel = res.investment ? <div className="an-stack"><InvestmentResults inv={res.investment} snap={snap} sim={res.simulation} start={Number(profile.existing_investments) || 0} /></div> : none("investment result");
  else if (tab === "Optimizer") panel = nothing ? <NothingToInvest snap={snap} /> : <OptimizerTab o={res.optimizer} taxOn={taxOn} openTax={() => setTab("Tax")} />;
  else if (tab === "Tax") panel = <TaxTab />;
  else panel = <ProjectionTab sim={res.simulation} snap={snap} nothing={nothing} start={Number(profile.existing_investments) || 0} />;

  return (
    <>
      <PageHeader title="Reports" subtitle={ranOn ? `${sub} Last run ${ranOn}.` : sub} status={partlyLine(last)} />
      <div className="an-stack">
        <RunBanners resp={last} />
        <SourceConflicts snap={snap} />
        <ReportDetails last={last} profile={profile} snap={snap} exportOn={exportOn} />
        <div className="rp-tabs" role="tablist" aria-label="Report sections">
          {TABS.map((t, i) => (
            <button key={t} ref={(el) => { refs.current[t] = el; }} type="button" role="tab" id={"tab-" + t} aria-selected={tab === t} aria-controls="report-panel"
              tabIndex={tab === t ? 0 : -1} className="rp-tab" onClick={() => setTab(t)} onKeyDown={(e) => onKey(e, i)}>{TAB_LABEL[t]}</button>
          ))}
        </div>
        <div id="report-panel" role="tabpanel" aria-labelledby={"tab-" + tab} className="rp-panel">{panel}</div>
        <Disclaimer />
      </div>
    </>
  );
}

const MISSING_LABEL: Record<string, string> = {
  credit_score: "Credit score", monthly_debt_payment: "Monthly debt payment", monthly_credit_spend: "Monthly card spend",
  existing_savings: "Savings", existing_investments: "Existing investments", existing_debts: "Total debt",
  forward_flow: "Expected income and bills for the coming months", eligible_liquid_cash: "How much of your cash is free to use",
  household_inventory: "Confirmed household finances", profile: "Saved profile",
};

/** Plain sentence on where the figures come from; mirrors finance_snapshot_service.source_note. */
function sourceNote(snap: any): string {
  const coverage = String(snap?.coverage || "");
  const raw = String(snap?.source_revision_vector?.ledger_month || snap?.as_of || "");
  const m = /^(\d{4})-(\d{2})/.exec(raw);
  const month = m ? new Date(Number(m[1]), Number(m[2]) - 1, 1).toLocaleString("en-IN", { month: "long", year: "numeric" }) : raw;
  if (coverage.startsWith("observed_ledger")) {
    let note = "income and spending come from your imported bank entries for " + month;
    if (coverage.includes("partial_or_unverified")) note += "; some rows in that month still need a category, so treat these totals as rough";
    if (coverage.includes("stale_sources")) note += "; entries changed after this month was summed up, so refresh the monthly report";
    return note;
  }
  let note = "your saved profile figures, not verified against bank records";
  if (coverage.includes("ledger_month_unverified")) note += ". Your imported entries for " + month + " are not used yet because some rows still need a category or a matching transfer, such as cash withdrawals or a card bill payment";
  return note;
}
const STATUS_TEXT: Record<string, string> = { complete: "Complete", degraded: "Partly rules-only", partial: "Partial", failed: "Failed" };

/** Report row, sources and assumptions, and export state. Only the latest saved analysis exists in this build. */
function ReportDetails({ last, profile, snap, exportOn }: { last: any; profile: any; snap: any; exportOn: boolean }) {
  const ran = last.completed_at ? formatDate(last.completed_at) : "unknown date";
  const captured = snap.created_at ? formatDate(snap.created_at) : "not recorded";
  const missing = (snap.missing_inputs || []).map((k: string) => MISSING_LABEL[k] || k.replace(/_/g, " "));
  const status = STATUS_TEXT[last.status] || "Saved";
  const rows = [
    { label: "Report", value: "Latest saved analysis sections · latest run " + ran },
    { label: "Status", value: last.stale ? status + " · out of date, run it again" : status },
    { label: "Based on", value: snap.profile_revision !== undefined && snap.profile_revision !== null ? "Profile revision " + snap.profile_revision + ", snapshot captured " + captured : "Input revision not recorded" },
    { label: "Current profile", value: profile?.revision !== undefined ? "Revision " + profile.revision + (profile.updated_at ? ", saved " + formatDate(profile.updated_at) : "") : "Revision not recorded" },
    { label: "Calculation rules", value: snap.rule_version || "not recorded" },
  ];
  return (
    <Card title="About this report" action={exportOn ? <ExportPdf /> : undefined}><details className="rp-report-context"><summary>Sources, input versions and limits</summary>
      <Ledger className="an-ledger-plain" caption="Report details" rows={rows} />
      {Object.entries(last.section_status?._meta || {}).length ? <details className="rp-section-sources"><summary>Dates and input versions by section</summary><ul className="an-list">{Object.entries(last.section_status._meta).map(([name, value]) => { const m = value as any; return <li key={name}>{name}: {m.completed_at ? formatDate(m.completed_at) : "date not recorded"} · profile revision {m.profile_revision ?? "unknown"}{m.stale ? " · out of date" : ""}</li>; })}</ul></details> : null}
      <div className="rp-sources">
        <h3 className="rp-h3">Sources and assumptions</h3>
        <ul className="an-list">
          <li>Where the figures come from: {sourceNote(snap)}.</li>
          <li>Emergency fund target: 6 months of declared expenses (fixed rule).</li>
          <li>Buffer: 10% of the amount left after expenses, debt payments and the reserve top-up is kept back (fixed rule).</li>
          <li>{missing.length ? "Missing from the saved inputs: " + missing.join(", ") + "." : "No missing inputs were recorded in this snapshot."}</li>
        </ul>
      </div>
      <p className="an-muted">This screen combines the latest saved result for each section; sections may come from different runs. A browsable run history is not available here. {exportOn ? "Download PDF saves these sections, with your saved tax estimate if you made one, as one file. It uses the saved results and does not run the analysis again." : "Export: not available for analysis reports yet."}</p></details>
    </Card>
  );
}

function SummaryTab({ s, snap, nothing, taxText }: { s: any; snap: any; nothing: boolean; taxText: string }) {
  if (!s) return none("summary");
  const k = s.key_numbers || {};
  const safe = safeAmount(snap);
  const rows = [
    { label: "Left after everyday expenses", value: formatINR(k.monthly_surplus) },
    ...(Number.isSafeInteger(snap?.monthly_debt_payment_paise) && snap.monthly_debt_payment_paise > 0 && Number.isSafeInteger(snap?.surplus_paise)
      ? [{ label: "Left after expenses and EMIs", value: formatINR(Math.max(0, snap.surplus_paise - snap.monthly_debt_payment_paise) / 100) }] : []),
    { label: "Monthly shortfall", value: formatINR(k.monthly_shortfall) },
    { label: "Safe to invest each month", value: safe !== null ? formatINR(safe) : "Not available" },
    { label: "Emergency fund gap", value: formatINR(k.emergency_fund_gap) },
    { label: "Annual tax saving", value: taxText },
  ].filter(Boolean) as { label: string; value: string }[];
  return (
    <div className="an-stack">
      {!nothing && s.executive_summary ? <Card title="Summary"><p className="rp-lead">{tidy(s.executive_summary)}</p></Card> : null}
      {nothing ? <NothingToInvest snap={snap} /> : null}
      <Card title="Key numbers"><Ledger className="an-ledger-plain" caption="Key numbers from your last analysis" rows={rows} /></Card>
      {!nothing && (s.quick_wins || []).length ? <Card title="Quick wins"><TextList items={s.quick_wins} /></Card> : null}
      {!nothing && (s.top_priorities || []).length ? <Card title="Top priorities"><TextList items={s.top_priorities.map(textOf)} /></Card> : null}
      {!nothing && s.personalized_message ? <Card><p>{tidy(s.personalized_message)}</p></Card> : null}
    </div>
  );
}

/** Pilot preview: the latest saved analysis as one PDF. */
function ExportPdf() {
  const [busy, setBusy] = useState(false);
  async function download() {
    setBusy(true);
    const blob = await fetchBlob("/analysis/last/export.pdf");
    setBusy(false);
    if (!blob) { toast("The PDF could not be made. You can make a few each day, so try again later.", 6000); return; }
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = "advisor-analysis.pdf";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }
  return <Button size="sm" onClick={() => void download()} loading={busy} loadingLabel="Making PDF…">Download PDF</Button>;
}

function OptimizerTab({ o, taxOn, openTax }: { o: any; taxOn: boolean; openTax: () => void }) {
  if (!o) return none("optimizer result");
  const ops = (o.optimization_opportunities || []).map(textOf).filter(Boolean);
  return (
    <div className="an-stack">
      <Card title="Opportunities found">{ops.length ? <TextList items={ops} /> : <p className="an-muted">None found.</p>}</Card>
      <Card title="Tax">{taxOn
        ? <><p className="an-muted">Compare the old and new tax regimes for FY 2026-27 from your own figures. It is an educational estimate, not tax advice.</p><div><Button size="sm" onClick={openTax}>Open the Tax tab</Button></div></>
        : <p className="an-muted">{o.tax_status === "unavailable" ? "Tax suggestions are not available yet. We don't guess a saving." : "See suggestions above."}</p>}</Card>
    </div>
  );
}

function ProjectionTab({ sim, snap, nothing, start }: { sim: any; snap: any; nothing: boolean; start: number }) {
  if (nothing) return <NothingToInvest snap={snap} />;
  if (!sim) return none("projection");
  if (sim.projection?.status === "unavailable") return <Card title="Projection"><ProjectionUnavailable sim={sim} /></Card>;
  return (
    <div className="an-stack">
      <Card title="Projection">
        <ProjectionBlock sim={sim} start={start} />
      </Card>
      {sim.key_insight ? <Card><p>{tidy(sim.key_insight)}</p></Card> : null}
    </div>
  );
}


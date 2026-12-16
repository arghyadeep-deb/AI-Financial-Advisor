import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, loadLast, contributionState, runAnalysis, state } from "../lib";
import { Banner, Button, Card, Icon, LinkButton, LoadingSteps, PageHeader, StatusDot, useStepProgress } from "../ui";
import { QuotaMeter, ScoreScale } from "../charts";
import { compactInr, fitClass, formatDate, formatINR, formatPaiseExact } from "../format";
import {
  CashLedger, Disclaimer, SourceConflicts, HORIZON_WORD, LoadingBody, NothingToInvest, ProfileMissing, ProjectionBlock, RISK_LABEL, RunBanners, SplitBlock,
  TextList, componentRows, partlyLine, safeAmount, tidy, useSaved, weakest, textOf, uniqueSteps,
} from "./analysisShared";
import "./dashboard.css";

type Step = { label: string; done: boolean; href: string };

async function loadSteps(profile: any, last: any): Promise<Step[]> {
  const steps: Step[] = [
    { label: "Tell us about your money", done: !!profile, href: "#/profile" },
    { label: "Run your first analysis", done: !!last.found, href: "#/dashboard" },
  ];
  const fmt = await api("/statement-formats");
  const imports = fmt.ok && fmt.data && fmt.data.enabled ? await api("/statement-imports") : null;
  if (imports && imports.ok) {
    steps.push({ label: "Add a bank statement and confirm it", done: imports.data.some((j: any) => j.state === "completed"), href: "#/statements" });
    const made = await api("/monthly-reports");
    steps.push({ label: "Create your first monthly report", done: made.ok && made.data.length > 0, href: "#/monthly" });
  }
  return steps;
}

function Checklist({ steps }: { steps: Step[] }) {
  if (steps.every((s) => s.done)) return null;
  const next = steps.find((s) => !s.done);
  return (
    <Card title="Getting started">
      <ol className="dash-check">
        {steps.map((s) => (
          <li key={s.label} className={s.done ? "is-done" : s === next ? "is-next" : "is-later"}>
            <span className="dash-check-mark" aria-hidden="true">{s.done ? <Icon name="check" size={16} /> : null}</span>
            <span className="sr-only">{s.done ? "Done: " : s === next ? "Next: " : "Later: "}</span>
            <a href={s.href}>{s.label}</a>
          </li>
        ))}
      </ol>
    </Card>
  );
}

export function Dashboard() {
  const { data, refresh } = useSaved();
  const [steps, setSteps] = useState<Step[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [changed, setChanged] = useState(false);
  const step = useStepProgress(busy);
  const running = useRef(false);

  useEffect(() => {
    if (!data) return;
    let live = true;
    void loadSteps(data.profile, data.last).then((s) => { if (live) setSteps(s); });
    return () => { live = false; };
  }, [data]);

  async function run() {
    if (running.current) return;
    running.current = true;
    setBusy(true); setErr(null); setChanged(false);
    const r = await runAnalysis("full");
    if (r.staleSnapshot) {
      // The numbers moved on. The snapshot is reloaded; show the new figures and offer the run again.
      await refresh();
      running.current = false; setBusy(false); setChanged(true);
      return;
    }
    if (!r.ok) { running.current = false; setBusy(false); setErr(r.error); return; }
    await loadLast(true);
    await refresh();
    running.current = false;
    setBusy(false);
  }

  if (!data) return <><PageHeader title="Dashboard" /><LoadingBody /></>;
  const { profile, last } = data;
  const name = state.user?.name;
  const found = !!last.found;

  if (!profile) {
    return (
      <>
        <PageHeader title="Dashboard" subtitle={name ? `Hello, ${name}.` : undefined} />
        <div className="an-stack">
          {steps ? <Checklist steps={steps} /> : null}
          <Banner kind="info" action={<a href="#/profile">Go to profile</a>}>Complete your profile first so we can calculate anything.</Banner>
        </div>
      </>
    );
  }

  const res = last.results || {};
  const snap = last.snapshot || {};
  const hl = res.health || {}, inv = res.investment || {}, sim = res.simulation || {}, sum = res.summary || {};
  const none = found && contributionState(snap) !== "available";
  const safe = safeAmount(snap, inv);
  const known = typeof hl.overall_score === "number";
  const rows = componentRows(hl);
  const weak = weakest(rows);
  const savedOn = profile.updated_at ? formatDate(profile.updated_at) : "";
  const ranOn = last.completed_at ? formatDate(last.completed_at) : "";
  const sub = [name ? `Hello, ${name}.` : "", savedOn ? `Profile saved ${savedOn}.` : "", found && ranOn ? `Analysis run ${ranOn}.` : ""].filter(Boolean).join(" ");
  const pri = (sum.top_priorities || []).map(textOf).filter(Boolean);
  const priorities = pri.length ? pri : (hl.priority_actions || []);
  // With no investable amount, only spending, debt and input actions are shown; investment wording is dropped here too.
  const NO_INVEST = /\b(invest\w*|sips?|funds?|stocks?|shares?|bonds?|mutual|elss|nps|ppf|tax\w*|80c|80d|buy\w*|sell\w*|switch\w*|redeem\w*|gold|crypto\w*|equity|allocat\w*|portfolio|returns?|market)\b/i;
  const shownPriorities = none ? priorities.filter((t: string) => typeof t === "string" && !NO_INVEST.test(t)) : priorities;
  const shownWins = none ? (sum.quick_wins || []).filter((t: string) => typeof t === "string" && !NO_INVEST.test(t)) : (sum.quick_wins || []);
  const ct = sim.current_trajectory, ot = sim.optimized_trajectory;
  const summaryText = !none && safe !== null && sum.executive_summary ? tidy(sum.executive_summary) : "";
  const reentry = (profile.needs_reentry || []).length > 0;
  // Optional balances left blank are counted as 0; say which results that affects.
  const assumedZero: any[] = Array.isArray(profile.assumed_zero_inputs) ? profile.assumed_zero_inputs : [];

  const action = (
    <Button variant={found ? "secondary" : "primary"} loading={busy} loadingLabel="Analysing…" onClick={run}>{found ? "Run analysis again" : "Run full analysis"}</Button>
  );

  return (
    <>
      <PageHeader title="Dashboard" subtitle={sub || undefined} action={action} status={found ? partlyLine(last) : undefined} />
      <div className="an-stack">
        {steps ? <Checklist steps={steps} /> : null}
        {reentry ? <Banner kind="warn" action={<a href="#/profile">Fix profile</a>}>Some saved values need to be re-entered before analysis can run.</Banner> : null}
        {!reentry && assumedZero.length ? <Banner kind="info" lead="Estimated with 0 for blank balances." action={<a href="#/profile">Add amounts</a>}><ul>{assumedZero.map((n: any) => <li key={n.field}>{n.effect}</li>)}</ul>Other results use the amounts you entered.</Banner> : null}
        <div aria-live="polite">
          {err ? <Banner kind="bad">{err}</Banner> : null}
          {changed ? <Banner kind="info" lead="Your numbers changed." action={<Button size="sm" onClick={run}>Try again</Button>}>Something you saved moved the figures while this was running, so we reloaded them. Nothing was lost; run the analysis again to use the new numbers.</Banner> : null}
        </div>
        {busy ? <Card><LoadingSteps current={step} /></Card> : null}

        {!found && !busy ? (
          <Card>
            <div className="dash-empty">
              <h2 className="dash-empty-title">No analysis yet</h2>
              <p>Run your first full analysis to see a profile-based estimate and health score. Some results require additional information.</p>
            </div>
          </Card>
        ) : null}

        {found && last.stale ? (
          // The profile changed after this analysis. Its figures describe the old profile, so none are shown beside
          // the new profile's facts; the page offers the run that refreshes them.
          <>
            <RunBanners resp={last} onRefresh={run} refreshing={busy} />
            <Card>
              <div className="dash-empty">
                <h2 className="dash-empty-title">Figures are hidden until you run the analysis again</h2>
                <p>They came from your earlier profile, so they would disagree with the saved numbers. Use Run it again in the notice above to see the position for your current profile.</p>
              </div>
            </Card>
          </>
        ) : found ? (
          <>
            <RunBanners resp={last} onRefresh={run} refreshing={busy} />
            <SourceConflicts snap={snap} />
            <Opening snap={snap} safe={safe} none={none} reason={inv.contribution?.reason} summaryText={summaryText} partial={last.status === "degraded" || last.status === "partial"}
              priorities={safe === null ? [] : shownPriorities} wins={safe === null ? [] : shownWins}
              health={<HealthBrief known={known} hl={hl} rows={rows} weak={weak} />} />

            {!none && safe !== null && !Object.keys(inv.portfolio_allocation || {}).some((k) => k.toLowerCase() === "crypto") && Object.keys(inv.portfolio_allocation || {}).length ? (
              <div className="an-row">
                <Card title={`Suggested split of ${formatINR(safe)}`} className="an-col-5">
                  <p className="an-card-sub">Set by rules from your {RISK_LABEL[profile.risk_tolerance]?.toLowerCase() || "saved"} risk comfort and {HORIZON_WORD[profile.investment_horizon] || "saved"} horizon.</p>
                  <SplitBlock inv={inv} safe={safe} />
                  <a className="dash-link" href="#/portfolio">See the SIP breakdown</a>
                </Card>
                {false && ct && ot ? (
                  <Card title={`With this plan, about ${compactInr(ot.corpus_10yr)} in 10 years`} className="an-col-7">
                    <p className="an-card-sub">vs {compactInr(ct.corpus_10yr)} on your current path</p>
                    <ProjectionBlock sim={sim} start={Number(profile.existing_investments) || 0} hideTable />
                  </Card>
                ) : null}
              </div>
            ) : null}

            <Disclaimer />
          </>
        ) : null}
      </div>
    </>
  );
}

const rupees = (paise: number) => formatPaiseExact(paise, { decimals: "none", missing: "—" });

/** The month the declared figures describe, e.g. "November 2026". Falls back to the plain date. */
function periodOf(asOf: unknown): string {
  const d = typeof asOf === "string" ? new Date(asOf) : null;
  if (d && !Number.isNaN(d.getTime())) return d.toLocaleDateString("en-IN", { month: "long", year: "numeric" });
  return typeof asOf === "string" && asOf ? formatDate(asOf) : "";
}

/** Opening composition: the period, the planning amount, what sits between income and that amount, the reserve gap and one next step. */
function Opening({ snap, safe, none, reason, summaryText, partial, priorities, wins, health }:
  { snap: any; safe: number | null; none: boolean; reason: string | undefined; summaryText: string; partial: boolean; priorities: unknown[]; wins: unknown[]; health: ReactNode }) {
  const inc = snap.income_paise, exp = snap.expenses_paise, net = snap.surplus_paise, flow = snap.flow_capacity_paise, gap = snap.emergency_gap_paise;
  const period = periodOf(snap.as_of);
  const steps = uniqueSteps([...priorities, ...wins].map(textOf).filter(Boolean));
  const [first, ...more] = steps;
  const asOf = snap.as_of ? formatDate(snap.as_of) : "";
  // Deficit: spending and obligations exceed income. The headline leads with the shortfall, in INR.
  const short = typeof snap.shortfall_paise === "number" && snap.shortfall_paise > 0 ? snap.shortfall_paise : 0;
  return (
    <section className="dash-open" aria-label="This month">
      <div className="ui-card dash-lead">
        <div className="ui-card-body">
          <p className="dash-eyebrow">{period ? <strong>{period}</strong> : null}{period ? " · " : ""}Declared figures{asOf ? `, as of ${asOf}` : ""}. Not verified against bank statements.</p>
          {short > 0 ? <p className="dash-deficit" role="status">{`${rupees(short)} short this month`}</p> : null}
          <h2 id="hero-h" className="dash-h2">Estimated amount left each month</h2>
          <p className={"dash-fig " + fitClass(safe !== null ? formatINR(safe) : "")}>{safe !== null ? formatINR(safe) : "—"}</p>
          {safe === null ? <p className="dash-unknown">Not worked out yet.</p> : null}
          <dl className="dash-steps" aria-label="From income to the safe amount">
            {typeof inc === "number" && typeof exp === "number" ? <div><dt>Income − spending</dt><dd className={(typeof net === "number" && net < 0 ? "is-neg " : "") + fitClass(typeof net === "number" ? rupees(net) : "")}>{typeof net === "number" ? rupees(net) : "—"}</dd><dd className="dash-sub">{formatINR(inc / 100)} − {formatINR(exp / 100)}, as declared</dd></div> : null}
            {typeof flow === "number" ? <div><dt>After debt payments and reserve top-up</dt><dd className={fitClass(rupees(flow))}>{rupees(flow)}</dd><dd className="dash-sub">Money remaining once commitments are met</dd></div> : null}
            {typeof gap === "number" ? <div><dt>Emergency-fund gap</dt><dd className={fitClass(rupees(gap))}>{rupees(gap)}</dd><dd className="dash-sub">Six months of expenses, less savings</dd></div> : null}
          </dl>
          {none ? <div className="dash-note"><NothingToInvest snap={snap} reason={reason} /></div> : null}
          {summaryText ? <p className="dash-summary">{summaryText}</p> : null}
          <details className="dash-disc dash-ledger">
            <summary><span>How the safe amount is worked out</span><Icon name="chevron" size={16} /></summary>
            <div className="dash-disc-body"><CashLedger snap={snap} /></div>
          </details>
          <p className="dash-rules">Fixed rules calculated this.{partial ? "" : " The AI explains it. It can't change it."}</p>
        </div>
      </div>
      <div className="dash-side">
        <div className="ui-card dash-next">
          <div className="ui-card-body">
            <h2 className="dash-h2">Next step</h2>
            {first ? <p className="dash-next-text">{first}</p> : <p className="dash-unknown">No step to suggest right now.</p>}
            <div className="dash-next-actions"><LinkButton variant="primary" href={safe !== null && !none ? "#/portfolio" : "#/profile"}>{safe !== null && !none ? "See the full plan" : "Check your profile"}</LinkButton></div>
            {more.length ? (
              <details className="dash-disc">
                <summary><span>{more.length} more {more.length === 1 ? "step" : "steps"}</span><Icon name="chevron" size={16} /></summary>
                <div className="dash-disc-body"><ol className="an-steps">{more.map((t, i) => <li key={i}><span className="an-step-n">{i + 2}</span><span>{t}</span></li>)}</ol></div>
              </details>
            ) : null}
          </div>
        </div>
        {health}
      </div>
    </section>
  );
}

function HealthBrief({ known, hl, rows, weak }: { known: boolean; hl: any; rows: ReturnType<typeof componentRows>; weak: ReturnType<typeof weakest> }) {
  return (
    <section className="ui-card dash-health" aria-labelledby="health-h">
      <div className="ui-card-body">
        <div className="dash-health-head">
          <h2 id="health-h" className="dash-h2">Health score</h2>
          {known ? <div className="dash-score"><span className="dash-score-n">{Math.round(hl.overall_score)}</span><span className="dash-score-of">/ 100</span><span className="dash-score-g" aria-label={"Grade " + (hl.grade || "N/A")}>{hl.grade || "N/A"}</span></div> : null}
        </div>
        {!known ? <p className="dash-unknown">Not enough information for a score yet.</p> : null}
        <ScoreScale score={known ? hl.overall_score : null} grade={hl.grade} />
        {weak ? <p className="dash-pull-line"><strong>{weak.label}</strong> is {weak.value} (target {weak.benchmark}).</p> : known ? <p className="dash-pull-line">Every part is on track.</p> : null}
        {rows.length ? (
          <details className="dash-disc">
            <summary><span>Score parts</span><Icon name="chevron" size={16} /></summary>
            <ul className="dash-parts">
              {rows.map((r) => <li key={r.key}><span className={r === weak ? "dash-part-weak" : ""}>{r.label}</span><StatusDot status={r.status}>{r.word}</StatusDot></li>)}
            </ul>
          </details>
        ) : null}
        <a className="dash-link" href="#/health">Open health</a>
      </div>
    </section>
  );
}

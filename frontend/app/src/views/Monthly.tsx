import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { api } from "../lib";
import { fetchBlob } from "../legacy/api.js";
import { formatDate } from "../format";
import { Banner, Button, Checkbox, EmptyState, Field, Icon, Ledger, LinkButton, PageHeader, Select, SkeletonRows, Table, TextInput } from "../ui";
import { Section, SectionCard, categoryLabel, entryCategoryLabel, exact, readableInr, useIsMounted, whole } from "./money/common";
import "./money/money.css";

const SUB = "Totals come only from entries you confirmed. Anything unknown stays unknown.";

function previousMonth() {
  const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() - 1);
  return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
}

const FILTER_KEY = "monthly.filter";
function savedFilter(): { category?: string; text?: string } { try { return JSON.parse(sessionStorage.getItem(FILTER_KEY) || "{}") || {}; } catch { return {}; } }
function saveFilter(v: unknown) { try { sessionStorage.setItem(FILTER_KEY, JSON.stringify(v)); } catch { /* private mode: filters just do not persist */ } }

function Coverage({ report }: { report: any }) {
  const snap = report.snapshot, out: ReactNode[] = [];
  if (report.stale) out.push(<Banner key="s" kind="warn" lead="Out of date.">Your accounts changed after this report was made. Create it again to refresh.</Banner>);
  if (!snap.selected_scope_complete) {
    const gaps = Object.values<any>(snap.coverage || {}).reduce((n, c) => n + (c.missing_verified_dates || []).length, 0);
    out.push(<Banner key="c" kind="warn" lead="Not every day is covered.">{gaps} day(s) in this month have no checked statement, so these totals may be incomplete.</Banner>);
  }
  if (snap.metrics && snap.metrics.classification_complete === false) out.push(<Banner key="k" kind="info">Some entries are not categorised yet, so spending is shown as a total without a breakdown.</Banner>);
  return out.length ? <div className="mn-stack">{out}</div> : null;
}

function Detail({ r }: { r: any }) {
  const comps = (r.components || []).map((c: any) => entryCategoryLabel(c.category) + " " + exact(c.amount_paise) + (c.budget_category ? " (budget: " + categoryLabel(c.budget_category) + ")" : ""));
  const refs = (r.evidence || []).map((e: any) => "import " + String(e.import_id).slice(0, 8) + ", row " + String(e.row_id).slice(0, 8));
  return (
    <div className="mn-stack-sm">
      <p className="mn-note-2">Where this came from: {r.origin || "unknown"}, entry revision {r.revision}.</p>
      {comps.length ? <p className="mn-note-2">Split into: {comps.join("; ")}</p> : null}
      <p className="mn-note">{refs.length ? "Statement rows: " + refs.join("; ") : "No statement row (entered by hand)."}</p>
      <p className="mn-note-2"><a href="#/statements">Open statements</a></p>
    </div>
  );
}

function Entries({ report }: { report: any }) {
  const all: any[] = report.snapshot.sources || [];
  const cats = useMemo(() => [...new Set(all.flatMap((r) => (r.components || []).map((c: any) => c.category as string)))].sort(), [all]);
  const [cat, setCat] = useState(() => { const s = savedFilter().category || ""; return s; });
  const [text, setText] = useState(() => savedFilter().text || "");
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const activeCat = cats.includes(cat) ? cat : "";
  useEffect(() => { saveFilter({ category: activeCat, text }); }, [activeCat, text]);
  if (!all.length) return <p className="mn-note-2">No confirmed entries in this month.</p>;
  const q = text.trim().toLowerCase();
  const rows = all.filter((r) => (!activeCat || (r.components || []).some((c: any) => c.category === activeCat)) && (!q || (r.description || "").toLowerCase().includes(q)));
  const shown = rows.slice(0, 200);


  return (
    <div className="mn-stack">
      <div className="mn-grid">
        <Field label="Category" id="mr_cat"><Select options={[{ value: "", label: "All categories" }, ...cats.map((c) => ({ value: c, label: entryCategoryLabel(c) }))]} value={activeCat} onChange={(e) => setCat(e.target.value)} /></Field>
        <Field label="Search description" id="mr_find"><TextInput type="search" autoComplete="off" value={text} onChange={(e) => setText(e.target.value)} /></Field>
      </div>
      {!rows.length ? <p className="mn-note-2">No entries match these filters.</p> : (
        <div className="table-scroll ui-tablebox" tabIndex={0} role="region" aria-label="Entries behind these numbers">
          <table className="ui-table ui-table-w640">
            <caption className="sr-only">Entries behind these numbers</caption>
            <thead><tr><th scope="col">Date</th><th scope="col">Description</th><th scope="col" className="ui-right">Amount</th><th scope="col">Category</th><th scope="col">Details</th></tr></thead>
            <tbody>
              {shown.flatMap((r) => {
                const k = String(r.entry_id ?? r.id ?? r.posting_date + r.description + r.amount_paise);
                const on = !!open[k];
                return [
                  <tr key={k}>
                    <td>{formatDate(r.posting_date)}</td><td>{r.description || ""}</td>
                    <td className={"ui-right " + (r.amount_paise >= 0 ? "mn-pos" : "mn-neg")}>{exact(r.amount_paise)}</td>
                    <td>{(r.components || []).map((c: any) => entryCategoryLabel(c.category)).join(", ") || "Not sure yet"}</td>
                    <td><Button variant="ghost" size="sm" className="mn-table-btn" aria-expanded={on} onClick={() => setOpen((o) => ({ ...o, [k]: !on }))}>Details</Button></td>
                  </tr>,
                  on ? <tr key={k + "d"} className="mn-detail-row"><td colSpan={5}><Detail r={r} /></td></tr> : null,
                ];
              })}
            </tbody>
          </table>
        </div>
      )}
      {rows.length > shown.length ? <p className="mn-note">Showing the first {shown.length} of {rows.length} entries. Download the CSV for all of them.</p> : null}
    </div>
  );
}

const METRIC_LABEL: Record<string, string> = { income_paise: "Money in", spending_paise: "Spending", debt_payment_paise: "Debt payments (EMIs)", cash_remaining_paise: "Cash remaining", recognized_surplus_paise: "Left over before debt payments" };

/** EMIs and loan repayments paid this month. Older reports did not store the total, so derive it from the saved parts. */
export function debtPayments(m: any): number {
  if (typeof m?.debt_payment_paise === "number") return m.debt_payment_paise;
  return (Number(m?.principal_paise) || 0) + (Number(m?.unsplit_debt_paise) || 0);
}

/** Money in − spending − debt payments. EMIs are real cash out, so they always count against what was left. */
export function cashRemaining(m: any): number {
  if (typeof m?.cash_remaining_paise === "number") return m.cash_remaining_paise;
  return (Number(m?.income_paise) || 0) - (Number(m?.spending_paise) || 0) - debtPayments(m);
}

/** The entries behind one total, fetched page by page from the saved report. Signed amounts are shown as recorded. */
function MetricEvidence({ report }: { report: any }) {
  const metrics = Object.keys(METRIC_LABEL).filter((k) => typeof report.snapshot.metrics?.[k] === "number");
  const [metric, setMetric] = useState(metrics[0] || "");
  const [rows, setRows] = useState<any[]>([]);
  const [next, setNext] = useState<number | null>(null);
  const [total, setTotal] = useState<number | null>(null);
  const [meta, setMeta] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const live = useIsMounted();
  async function load(offset: number) {
    setBusy(true); setErr(null);
    const r = await api(`/monthly-reports/${report.id}/transactions?metric=${encodeURIComponent(metric)}&offset=${offset}`);
    if (!live.current) return;
    setBusy(false);
    if (!r.ok) { setErr(r.error || "These entries could not be loaded. Please try again."); return; }
    setRows(offset === 0 ? r.data.sources : [...rows, ...r.data.sources]);
    setNext(r.data.next_offset ?? null); setTotal(r.data.total_sources ?? null); setMeta(r.data);
  }
  if (!metrics.length) return null;
  return (
    <div className="mn-stack">
      <div className="mn-grid">
        <Field label="Which total?" id="mr-ev-metric"><Select value={metric} onChange={(e) => { setMetric(e.target.value); setRows([]); setMeta(null); setNext(null); setErr(null); }} options={metrics.map((k) => ({ value: k, label: METRIC_LABEL[k] }))} /></Field>
      </div>
      <div className="mn-actions"><Button onClick={() => void load(0)} disabled={busy}>{busy && !rows.length ? "Loading…" : "Show the entries behind this total"}</Button></div>
      <div aria-live="polite">{err ? <Banner kind="bad">{err}</Banner> : null}</div>
      {meta ? (
        <div className="mn-stack-sm">
          <p className="mn-note-2">{METRIC_LABEL[metric]}: {exact(meta.metric?.value_paise)} from {total} {total === 1 ? "entry" : "entries"}. Amounts show their sign as recorded; the list is not a spending total on its own.</p>
          {meta.stale ? <Banner kind="warn" lead="This report is out of date.">Your entries changed after it was made. Make a new report to see current numbers.</Banner> : null}
          <Table stack caption={"Entries behind " + METRIC_LABEL[metric]} minWidth={420} rows={rows} getKey={(r: any) => r.entry_id} columns={[
            { key: "posting_date", header: "Date", rowHeader: true, render: (r: any) => formatDate(r.posting_date) },
            { key: "description", header: "Description", render: (r: any) => r.description || "No description" },
            { key: "amount_paise", header: "Amount", align: "right", render: (r: any) => exact(r.amount_paise) },
          ]} />
          {next !== null ? <div><Button onClick={() => void load(next)} disabled={busy}>Show more</Button></div> : null}
        </div>
      ) : null}
    </div>
  );
}

function Exports({ report }: { report: any }) {
  const [message, setMessage] = useState<string | null>(null);
  async function download(format: "csv" | "pdf") {
    setMessage(null);
    const blob = await fetchBlob(`/monthly-reports/${report.id}/export.${format}`);
    if (!blob) { setMessage(format === "pdf" ? "A PDF is only available for a current, finished report. If this one is out of date, make a new report, or download the CSV." : "CSV could not be downloaded. Please try again."); return; }
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = `monthly-report.${format}`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }
  return <div className="mn-stack"><div className="mn-actions">
    <Button onClick={() => void download("csv")} icon={<Icon name="doc" size={16} />}>Download CSV</Button>
    <Button onClick={() => void download("pdf")}>Download PDF</Button>
  </div><div aria-live="polite">{message ? <Banner kind="warn">{message}</Banner> : null}</div></div>;
}

/** Planned against actual spending, from the budget frozen into this report. A budget is not investment capacity. */
function BudgetVsActual({ snap }: { snap: any }) {
  const b = snap.budget;
  if (!b || b.status !== "available" || !b.lines) {
    return <p className="mn-note">No budget was saved for this month, so there is nothing to compare spending with.</p>;
  }
  const rows = Object.entries<any>(b.lines).map(([category, v]) => ({ category, ...v }));
  const over = rows.reduce((n, r) => n + (r.overspend_paise || 0), 0);
  return (
    <div className="mn-stack">
      <Table stack caption={"Planned and actual spending for " + (b.budget?.data?.month ?? "this month")} minWidth={420} rows={rows} getKey={(r: any) => r.category} columns={[
        { key: "category", header: "Category", rowHeader: true, render: (r: any) => categoryLabel(r.category) },
        { key: "allocated_paise", header: "Planned", align: "right", render: (r: any) => exact(r.allocated_paise) },
        { key: "actual_paise", header: "Actual", align: "right", render: (r: any) => exact(r.actual_paise) },
        { key: "overspend_paise", header: "Over plan", align: "right", render: (r: any) => (r.overspend_paise ? <span className="mn-neg">{exact(r.overspend_paise)}</span> : "None") },
      ]} />
      <p className="mn-note">{over ? "Spending went over plan in some categories." : "Spending stayed within plan."} These figures are frozen at the time this report was made. Card statements are not read yet, so card spending appears only if you entered it.</p>
    </div>
  );
}

function ReportBody({ report }: { report: any }) {
  const snap = report.snapshot, m = snap.metrics;
  const debt = debtPayments(m);
  const left = cashRemaining(m);
  return (
    <>
      <Section id="mr-totals" title={"Report for " + report.month} hint="Money in and out from confirmed entries.">
        <Coverage report={report} />
        <Ledger caption={"Totals for " + report.month} rows={[
          { label: "Money in", op: "+", value: whole(m.income_paise) },
          { label: "Spending", op: "−", value: whole(m.spending_paise) },
          { label: "Debt payments (EMIs)", op: "−", value: whole(debt) },
          { label: "Cash remaining", op: "=", kind: "total", value: <span className={left < 0 ? "mn-neg" : undefined}>{whole(left)}</span> },
        ]} />
        <p className="mn-note-2">Total money out: {whole(m.spending_paise + debt)} (spending {whole(m.spending_paise)} plus debt payments {whole(debt)}).</p>
        {m.shortfall_paise
          ? <Banner kind="warn" lead="Spending was higher than money in.">The gap is {whole(m.shortfall_paise)}. Nothing is suggested for investing until this is closed.</Banner>
          : left < 0
            ? <Banner kind="warn" lead="Spending and debt payments were higher than money in.">The gap is {whole(-left)}. Nothing is suggested for investing until this is closed.</Banner>
            : <Banner kind="info" lead="How much can you invest? We can't say yet.">Observed activity alone does not show future bills or how quickly you could reach your money, so no amount is suggested.</Banner>}
        {snap.comparison && snap.comparison.status === "available"
          ? <p className="mn-note-2">Compared with last month: money in {whole(snap.comparison.changes_paise.income_paise)}, money out {whole(snap.comparison.changes_paise.spending_paise)}.</p>
          : <p className="mn-note">No month-on-month comparison: it needs checked reports for both months.</p>}
        {snap.narrative ? <p className="mn-note-2">{readableInr(String(snap.narrative))}{snap.narrative_status && snap.narrative_status !== "deterministic" ? "" : " Written by fixed rules, not by an AI."}</p> : null}
        {snap.net_worth && snap.net_worth.status === "unavailable" ? <p className="mn-note">Net worth is not shown: it needs dated holdings and debt balances.</p> : null}
      </Section>
      <Section id="mr-budget" title="Budget against actual" hint="Planned spending for this month next to what was spent." stack><BudgetVsActual snap={snap} /></Section>
      <Section id="mr-entries" title="Entries behind these numbers" hint="Open a row to see where it came from." stack><Entries key={report.id} report={report} /><MetricEvidence key={"ev" + report.id} report={report} /><Exports key={report.id} report={report} /></Section>
    </>
  );
}

export function Monthly() {
  const mounted = useIsMounted();
  const [fmt, setFmt] = useState<any>(undefined);
  const [boot, setBoot] = useState<{ accounts: any[]; history: any[] } | { error: string } | null>(null);
  const [report, setReport] = useState<any>(null);
  const [month, setMonth] = useState(previousMonth());
  const [picked, setPicked] = useState<Record<string, boolean>>({});
  const [msg, setMsg] = useState<{ kind: "bad" | "warn"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    (async () => {
      const f = await api("/statement-formats");
      if (!mounted.current) return;
      setFmt(f.ok ? f.data : null);
      if (!f.ok || !f.data?.enabled) return;
      const [accounts, vector, history] = await Promise.all([api("/statement-accounts"), api("/statement-accounts/vector"), api("/monthly-reports")]);
      if (!mounted.current) return;
      if (!accounts.ok || !vector.ok) { setBoot({ error: accounts.error || vector.error || "Could not load your accounts." }); return; }
      const past = history.ok ? history.data : [];
      setBoot({ accounts: accounts.data, history: past });
      setPicked(Object.fromEntries(accounts.data.map((a: any) => [a.id, true])));
      if (past.length) setReport(past[0]);
    })();
  }, [mounted]);

  const head = <PageHeader title="Monthly report" subtitle={SUB} />;
  if (fmt === undefined || (fmt?.enabled && !boot)) return <>{head}<div aria-busy="true"><SkeletonRows rows={4} /></div></>;
  if (!fmt?.enabled) {
    return (
      <>{head}
        <EmptyState illustration="calendar" title="Monthly reports are not available yet."
          actions={<><LinkButton variant="primary" href="#/profile">Check your profile</LinkButton><LinkButton href="#/planning">Open your plan</LinkButton></>}>
          <p>When this opens, you will pick a month and get what came in, what went out and what was left, built only from statement entries you confirmed.</p>
          <p>Meanwhile, your profile and plan show the monthly numbers you declare yourself.</p>
        </EmptyState>
      </>
    );
  }
  if (boot && "error" in boot) return <>{head}<Banner kind="bad">{boot.error}</Banner></>;
  const { accounts, history } = boot as { accounts: any[]; history: any[] };
  if (!accounts.length) {
    return (
      <>{head}
        <EmptyState illustration="calendar" title="No accounts yet" actions={<LinkButton variant="primary" href="#/statements">Go to statements</LinkButton>}>
          <p>Add an account and confirm a statement first. A report is built from confirmed entries only.</p>
        </EmptyState>
      </>
    );
  }

  async function create(e: FormEvent) {
    e.preventDefault(); setMsg(null);
    const ids = accounts.filter((a) => picked[a.id]).map((a) => a.id);
    if (!/^\d{4}-\d{2}$/.test(month)) { setMsg({ kind: "bad", text: "Choose a month." }); return; }
    if (!ids.length) { setMsg({ kind: "bad", text: "Pick at least one account." }); return; }
    setBusy(true);
    const fresh = await api("/statement-accounts/vector");          // always the current revisions, never a cached copy
    const r = fresh.ok ? await api("/monthly-reports", { method: "POST", body: { month, account_ids: ids, expected_vector: fresh.data } }) : fresh;
    if (!mounted.current) return;
    setBusy(false);
    if (r.ok) setReport(r.data);
    else setMsg({ kind: r.status === 409 ? "warn" : "bad", text: r.status === 409 ? "Your accounts changed while this was being made. Please try again." : r.error || "The report could not be made." });
  }

  return (
    <>
      {head}
      <SectionCard>
        <Section id="mr-create" title="Create a report" hint="Pick a month and the accounts to include.">
          <form className="mn-form" onSubmit={create} noValidate aria-label="Create a report">
            <div className="mn-grid">
              <Field label="Month" id="mr_month"><TextInput type="month" max={new Date().toISOString().slice(0, 7)} value={month} onChange={(e) => setMonth(e.target.value)} /></Field>
            </div>
            <fieldset className="mn-fieldset">
              <legend className="mn-legend">Accounts to include</legend>
              {accounts.map((a) => <Checkbox key={a.id} id={"mr_" + a.id} label={a.label} checked={!!picked[a.id]} onChange={(e) => setPicked((p) => ({ ...p, [a.id]: e.target.checked }))} />)}
            </fieldset>
            <div aria-live="polite">{msg ? <Banner kind={msg.kind}>{msg.text}</Banner> : null}</div>
            <div className="mn-actions"><Button type="submit" variant="primary" loading={busy} loadingLabel="Creating…">Create report</Button></div>
          </form>
        </Section>
        {report ? <ReportBody report={report} /> : (
          <Section id="mr-none" title="No report yet" hint="Your first one shows here."><p className="mn-note-2">Choose a month above and create your first report.</p></Section>
        )}
        {history.length > 1 ? (
          <Section id="mr-earlier" title="Earlier reports" hint="Open one to look at it again.">
            <ul className="mn-list">
              {history.slice(1, 13).map((r) => (
                <li key={r.id}><div className="mn-list-row"><Button variant="ghost" onClick={() => { setReport(r); window.scrollTo({ top: 0 }); }}>{r.month + (r.stale ? " (out of date)" : "")}</Button></div></li>
              ))}
            </ul>
          </Section>
        ) : null}
      </SectionCard>
      <p className="mn-note mn-gap-top">Educational estimates from the information you entered. Not licensed investment, tax or credit advice.</p>
    </>
  );
}

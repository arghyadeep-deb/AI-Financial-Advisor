import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { api, loadProfile } from "../lib";
import { formatDate, formatPercent } from "../format";
import { Banner, Button, EmptyState, Field, Icon, LinkButton, PageHeader, Select, SkeletonRows, TextInput } from "../ui";
import { Section, SectionCard, categoryLabel, declared, exact, newKey, useIsMounted } from "./money/common";
import { DEFS, SINGULAR, type Kind } from "./planning/defs";
import { RecordForm, failure, type Lists, type Row } from "./planning/RecordForm";
import { GoalTracking } from "./planning/GoalTracking";
import "./money/money.css";

const KINDS: Kind[] = ["budgets", "obligations", "goals", "debts"];
const TITLE: Record<Kind, string> = { budgets: "Budgets", obligations: "Obligations", goals: "Goals", debts: "Debts" };
const HINT: Record<Kind, string> = {
  budgets: "What you plan to spend in each category in a month. A budget is not investment capacity.",
  obligations: "Bills and commitments you have declared, with due dates.",
  goals: "Experimental preview. Dated targets and the money set aside for them. No promised returns.",
  debts: "Experimental preview. Loans with their rate and minimum payment. Nothing is paid for you.",
};
const EMPTY: Record<Kind, string> = {
  budgets: "Add a month and the categories you want to cap.",
  obligations: "Add rent, EMIs or fees so you can see what is due and when.",
  goals: "Add a target amount and a date, and say where the money sits.",
  debts: "Add a loan with its balance and minimum payment to see it listed with your other commitments.",
};
const TAB_NOTE: Record<Kind, string> = { budgets: "Monthly limits by category", obligations: "Bills and EMIs with due dates", goals: "Targets with a date", debts: "Loans and minimum payments" };
const FIRST: Record<Kind, string> = { budgets: "Add your first budget", obligations: "Add your first bill", goals: "Add your first goal", debts: "Add your first debt" };
const CADENCE: Record<string, string> = { once: "one time", monthly: "monthly", annual: "every year" };

const titleOf = (_kind: Kind, row: Row) => String(row.data.label || row.data.month || "Untitled");
const sumLines = (lines: Record<string, number | null> | undefined) => Object.values(lines || {}).reduce<number>((a, b) => a + (b || 0), 0);

function summaryFigures(kind: Kind, d: any): { fig: string; meta: string } {
  if (kind === "budgets") { const n = Object.keys(d.lines || {}).length; return { fig: declared(sumLines(d.lines)) + " planned", meta: n + (n === 1 ? " category" : " categories") + (d.archived ? " · archived" : "") }; }
  if (kind === "obligations") return { fig: declared(d.amount_paise), meta: ["due " + formatDate(d.due_date), CADENCE[d.cadence], d.paused ? "paused" : null, d.archived ? "archived" : null].filter(Boolean).join(" · ") };
  if (kind === "goals") return { fig: declared(d.target_paise), meta: "by " + formatDate(d.target_date) + " · set aside " + declared(d.allocated_paise) + (d.archived ? " · archived" : "") };
  return { fig: declared(d.principal_paise), meta: [d.annual_rate_bps === null || d.annual_rate_bps === undefined ? "rate unknown" : formatPercent(d.annual_rate_bps / 100, { digits: 2 }) + " a year", "minimum " + declared(d.minimum_payment_paise), d.archived ? "archived" : null].filter(Boolean).join(" · ") };
}

/** Compact summary above the task tabs: only what is declared, what is due next, and what the plan does not change. */
function PlanOverview({ data }: { data: Record<Kind, Row[]> }) {
  const live = (k: Kind) => data[k].filter((r) => !r.data.archived);
  const obligations = live("obligations").filter((r) => !r.data.paused && r.data.due_date).sort((a, b) => String(a.data.due_date).localeCompare(String(b.data.due_date)));
  const next = obligations[0];
  const debts = live("debts");
  const owed = debts.reduce((a, r) => a + (r.data.principal_paise || 0), 0);
  const minimums = debts.reduce((a, r) => a + (r.data.minimum_payment_paise || 0), 0);
  const goals = live("goals");
  const setAside = goals.reduce((a, r) => a + (r.data.allocated_paise || 0), 0);
  const none = KINDS.every((k) => live(k).length === 0);
  if (none) return <p className="mn-note-2 pl-intro">Nothing is declared yet. Pick a section below and add your first item; each is saved as you add it.</p>;
  return (
    <section className="pl-summary" aria-label="Plan summary">
      <dl className="pl-facts">
        {live("budgets").length ? <div><dt>Budgets</dt><dd>{live("budgets").length}</dd><dd className="pl-sub">{live("budgets").length === 1 ? "month planned" : "months planned"}</dd></div> : null}
        {next ? <div><dt>Next due</dt><dd>{declared(next.data.amount_paise)}</dd><dd className="pl-sub">{next.data.label} · {formatDate(next.data.due_date)}</dd></div> : null}
        {debts.length ? <div><dt>Debts owed</dt><dd>{declared(owed)}</dd><dd className="pl-sub">Minimum {declared(minimums)} a month</dd></div> : null}
        {goals.length ? <div><dt>Set aside for goals</dt><dd>{declared(setAside)}</dd><dd className="pl-sub">{goals.length} {goals.length === 1 ? "goal" : "goals"}</dd></div> : null}
      </dl>
      <p className="mn-note">This plan is for your records. It does not change your saved profile, your safe-to-invest amount or any payment.</p>
    </section>
  );
}

function Facts({ kind, row }: { kind: Kind; row: Row }) {
  const d = row.data;
  const rows: [string, string][] = [];
  if (kind === "budgets") Object.entries<any>(d.lines || {}).forEach(([k, v]) => rows.push([categoryLabel(k), declared(v)]));
  else for (const [k, v] of Object.entries<any>(d)) if (k.endsWith("_paise")) { const l = k.replace(/_paise$/, "").replaceAll("_", " "); rows.push([l[0].toUpperCase() + l.slice(1), declared(v)]); }
  return (
    <div className="mn-stack-sm">
      {rows.length ? <dl className="mn-facts">{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl> : null}
      <p className="mn-note">Declared by you{row.created_at ? ", recorded " + formatDate(row.created_at) : ""}.</p>
      <details className="pl-tech"><summary>Technical details</summary><p className="mn-note">Reference: {row.id}. Version {row.revision}.</p></details>
    </div>
  );
}

function BudgetTools({ row, onSaved }: { row: Row; onSaved: (r: Row) => void }) {
  const [undoWhy, setUndoWhy] = useState("");
  const [reportId, setReportId] = useState("");
  const [reports, setReports] = useState<{ id: string; month: string }[] | null>(null);
  const [msg, setMsg] = useState<ReactNode>(null);
  const [lines, setLines] = useState<string[] | null>(null);
  const [pending, setPending] = useState<{ sig: string; key: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    void api("/monthly-reports").then((r) => { if (live) setReports(r.ok && Array.isArray(r.data) ? r.data.map((x: any) => ({ id: x.id, month: x.month })) : []); });
    return () => { live = false; };
  }, []);

  async function undo() {
    setMsg(null);
    const why = undoWhy.trim();
    if (!why) { setMsg(<Banner kind="bad">Enter a reason for undo.</Banner>); return; }
    const p = pending && pending.sig === why ? pending : { sig: why, key: newKey() };
    setPending(p); setBusy(true);
    const prev = await api("/budgets/" + encodeURIComponent(row.id) + "?revision=" + (row.revision - 1));
    if (!prev.ok) { setBusy(false); setMsg(failure(prev)); return; }
    const r = await api("/budgets/" + encodeURIComponent(row.id), { method: "PUT", body: { data: prev.data.data, expected_revision: row.revision, idempotency_key: p.key, reason: why } });
    setBusy(false);
    if (r.ok) onSaved(r.data); else setMsg(failure(r));
  }

  async function explain() {
    setMsg(null); setLines(null);
    if (!reportId) { setMsg(<Banner kind="bad">Choose a month first.</Banner>); return; }
    setBusy(true);
    const r = await api("/monthly-reports/" + encodeURIComponent(reportId));
    setBusy(false);
    if (!r.ok) { setMsg(failure(r)); return; }
    const b = r.data.snapshot?.budget;
    if (b?.budget?.id !== row.id || !b.lines) {
      // Not a dead end: say why and what to do next.
      const budgetMonth = typeof row.data?.month === "string" ? row.data.month : "";
      const why = budgetMonth && budgetMonth !== r.data.month
        ? `This budget is for ${budgetMonth}, and that report is for ${r.data.month}.`
        : `The ${r.data.month} report was made before this budget was saved, so it doesn't include it.`;
      setMsg(<Banner kind="info" lead="Nothing to compare yet.">{why} Create a new monthly report for {budgetMonth || "the budget's month"} on <a href="#/monthly">Monthly report</a>, then compare again.</Banner>);
      return;
    }
    setMsg(<p className="mn-note-2">Report for {r.data.month}, using version {b.budget.revision} of this budget. These numbers are frozen at the report date{r.data.stale ? ", and the report is now out of date" : ""}{r.data.snapshot.selected_scope_complete ? "" : ". It covers only part of your statements"}. A budget is not investment capacity.</p>);
    setLines(Object.entries<any>(b.lines).map(([c, v]) => `${categoryLabel(c)}: allocated ${exact(v.allocated_paise)}, actual ${exact(v.actual_paise)}, overspend ${exact(v.overspend_paise)}.`));
  }

  return (
    <div className="mn-tools">
      {row.revision > 1 ? (
        <div className="mn-stack-sm">
          <Field label="Reason for undo" id={"undo-" + row.id}><TextInput value={undoWhy} onChange={(e) => setUndoWhy(e.target.value)} maxLength={200} /></Field>
          <div><Button loading={busy} onClick={() => void undo()}>Undo last budget edit</Button></div>
        </div>
      ) : null}
      <div className="mn-stack-sm">
        {reports && reports.length ? (
          <Field label="Compare with a month" id={"explain-" + row.id} hint="Shows planned against actual spending from that month's report.">
            <Select value={reportId} onChange={(e) => setReportId(e.target.value)} options={[{ value: "", label: "Choose a month" }, ...reports.map((x) => ({ value: x.id, label: x.month }))]} />
          </Field>
        ) : <p className="mn-note">{reports === null ? "Loading monthly reports…" : "Planned-against-actual comparison needs a monthly report. None exists yet."}</p>}
        {reports && reports.length ? <div><Button disabled={busy} onClick={() => void explain()}>Compare with this month</Button></div> : null}
      </div>
      <div aria-live="polite">{msg}{lines ? <ul className="mn-plain-list">{lines.map((l) => <li key={l}>{l}</li>)}</ul> : null}</div>
    </div>
  );
}

function RecordRow({ kind, row, lists, onSaved }: { kind: Kind; row: Row; lists: Lists; onSaved: (r: Row) => void }) {
  const { fig, meta } = summaryFigures(kind, row.data);
  return (
    <li>
      <details className="mn-disc">
        <summary>
          <span className="mn-disc-title">{titleOf(kind, row)}</span>
          <span className="mn-disc-fig">{fig}</span>
          <span className="mn-disc-meta">{meta}</span>
          <Icon name="chevron" size={16} className="mn-disc-chev" />
        </summary>
        <div className="mn-disc-body">
          <Facts kind={kind} row={row} />
          <RecordForm kind={kind} row={row} lists={lists} onSaved={onSaved} />
          {kind === "budgets" ? <BudgetTools row={row} onSaved={onSaved} /> : null}
        </div>
      </details>
    </li>
  );
}

function KindSection({ kind, rows, setRows, lists, extra }: { kind: Kind; rows: Row[]; setRows: (f: (r: Row[]) => Row[]) => void; lists: Lists; extra?: ReactNode }) {
  const [more, setMore] = useState(rows.length >= 100);
  const [offset, setOffset] = useState(rows.length);
  const [loading, setLoading] = useState(false);
  const [moreMsg, setMoreMsg] = useState<ReactNode>(null);
  const replace = (r: Row) => setRows((s) => s.map((x) => (x.id === r.id ? r : x)));
  async function loadMore() {
    setLoading(true); setMoreMsg(null);
    const r = await api("/" + kind + "?offset=" + offset);
    setLoading(false);
    if (!r.ok) { setMoreMsg(failure(r)); return; }
    setRows((s) => { const seen = new Set(s.map((x) => x.id)); return [...s, ...r.data.filter((x: Row) => !seen.has(x.id))]; });
    setOffset((o) => o + r.data.length); setMore(r.data.length >= 100);
  }
  const s = SINGULAR[kind];
  const addRef = useRef<HTMLDetailsElement>(null);
  return (
    <Section id={"pl-" + kind} title={TITLE[kind]} hint={HINT[kind]} stack>
      {extra}
      {rows.length ? (
        <ul className="mn-list">{rows.map((row) => <RecordRow key={row.id + ":" + row.revision} kind={kind} row={row} lists={lists} onSaved={replace} />)}</ul>
      ) : (
        <div className="pl-first">
          <h3 className="pl-first-title">{FIRST[kind]}</h3>
          <p className="mn-note">{EMPTY[kind]}</p>
          <RecordForm kind={kind} row={null} lists={lists} lead onSaved={(r) => setRows((x) => [...x, r])} />
        </div>
      )}
      {more ? <div><Button loading={loading} onClick={() => void loadMore()}>Load more {kind}</Button></div> : null}
      <div aria-live="polite">{moreMsg}</div>
      {rows.length ? (
        <details className="mn-disc mn-disc-add" ref={addRef}>
          <summary><Icon name="plus" size={16} />Add another {s}</summary>
          <RecordForm kind={kind} row={null} lists={lists} onSaved={(r) => { setRows((x) => [...x, r]); if (addRef.current) addRef.current.open = false; }} />
        </details>
      ) : null}
    </Section>
  );
}

export function Planning() {
  const mounted = useIsMounted();
  const [state, setState] = useState<"loading" | "off" | "error" | "ready">("loading");
  const [err, setErr] = useState<string | null>(null);
  const [data, setData] = useState<Record<Kind, Row[]>>({ budgets: [], obligations: [], goals: [], debts: [] });
  const [accounts, setAccounts] = useState<Lists["accounts"]>([]);
  const [profile, setProfile] = useState<any>(null);
  const [kind, setKind] = useState<Kind>("budgets");

  const load = useCallback(async () => {
    setState("loading");
    const [res, acc, prof] = await Promise.all([Promise.all(KINDS.map((k) => api("/" + k))), api("/statement-accounts"), loadProfile(true)]);
    if (!mounted.current) return;
    if (res.some((r) => [404, 503].includes(r.status))) { setState("off"); return; }
    const bad = res.find((r) => !r.ok);
    if (bad) { setErr(bad.error); setState("error"); return; }
    setData({ budgets: res[0].data, obligations: res[1].data, goals: res[2].data, debts: res[3].data });
    setAccounts(acc.ok && Array.isArray(acc.data) ? acc.data.map((a: any) => ({ id: a.id, label: a.label })) : []);
    setProfile(prof); setState("ready");
  }, [mounted]);
  useEffect(() => { void load(); }, [load]);

  const setRows = (k: Kind) => (f: (r: Row[]) => Row[]) => setData((d) => ({ ...d, [k]: f(d[k]) }));
  const head = <PageHeader title="Plan" subtitle="Budgets and declared commitments. Goals and debt are experimental previews; no payments, trades or promised returns." />;

  if (state === "loading") return <>{head}<div aria-busy="true"><SkeletonRows rows={5} /></div></>;
  if (state === "off") {
    return (
      <>{head}
        <EmptyState illustration="ledger" title="Planning is not available yet.">
          <p>Budgets, bills, goals and debts will be kept here, each with its history of changes.</p>
          <p>Meanwhile your profile and analysis work as usual.</p>
        </EmptyState>
      </>
    );
  }
  if (state === "error") return <>{head}<Banner kind="bad" action={<Button variant="ghost" size="sm" onClick={() => void load()}>Try again</Button>}>{err}</Banner></>;

  const lists: Lists = { accounts, obligations: data.obligations.map((o) => ({ id: o.id, label: o.data.label })) };
  const owes = profile && typeof profile.existing_debts === "number";
  const debtNote = profile ? (
    <Banner kind="info" action={<LinkButton variant="ghost" size="sm" href="#/profile">Open profile</LinkButton>}>
      {owes ? <>Your profile says you owe {declared(Math.round(profile.existing_debts * 100))}{typeof profile.monthly_debt_payment === "number" ? " and pay " + declared(Math.round(profile.monthly_debt_payment * 100)) + " a month" : ""}. </> : <>Your profile does not have a debt figure yet. </>}
      Debts listed here are for planning. They do not change the profile figure.
    </Banner>
  ) : null;
  const profileGoals = profile ? ((profile.financial_goals || []) as string[]) : [];
  const goalNote = (
    <div className="mn-stack-sm" data-testid="goal-sections">
      <p className="mn-note-2"><strong>Tracked goals</strong> are the dated targets you add below, each with an amount and a date, so progress can be checked. <strong>Goals you listed in your profile</strong> are free text that guide the advice; they are not tracked here.</p>
      {profileGoals.length ? <p className="mn-note-2"><strong>Goals you listed in your profile:</strong> {profileGoals.join(", ")}.</p> : null}
      <h3 className="mn-note-2"><strong>Tracked goals</strong></h3>
    </div>
  );
  void DEFS;

  return (
    <>
      {head}
      <PlanOverview data={data} />
      <PlanTabs data={data} active={kind} onPick={setKind} />
      <SectionCard>
        {/* All four stay mounted so an unsaved draft in one tab survives a look at another. */}
        {KINDS.map((k) => (
          <div key={k} role="tabpanel" id={"pl-panel-" + k} aria-labelledby={"pl-tab-" + k} hidden={kind !== k}>
            <KindSection kind={k} rows={data[k]} setRows={setRows(k)} lists={lists} extra={k === "debts" ? debtNote : k === "goals" ? goalNote : null} />
            {/* Pilot preview: hidden unless the server says goal tracking is available. Reloads when a goal changes. */}
            {k === "goals" ? <GoalTracking refreshKey={data.goals.map((r) => r.id + ":" + r.revision).join(",")} /> : null}
          </div>
        ))}
      </SectionCard>
    </>
  );
}

/** Four task tabs with live counts. Arrow keys move between them. */
function PlanTabs({ data, active, onPick }: { data: Record<Kind, Row[]>; active: Kind; onPick: (k: Kind) => void }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  function key(e: KeyboardEvent<HTMLButtonElement>, i: number) {
    const n = e.key === "ArrowRight" ? (i + 1) % KINDS.length : e.key === "ArrowLeft" ? (i + KINDS.length - 1) % KINDS.length : e.key === "Home" ? 0 : e.key === "End" ? KINDS.length - 1 : null;
    if (n === null) return;
    e.preventDefault(); onPick(KINDS[n]); refs.current[n]?.focus();
  }
  return (
    <div className="pl-tabs" role="tablist" aria-label="Plan sections">
      {KINDS.map((k, i) => {
        const n = data[k].filter((r) => !r.data.archived).length;
        return (
          <button key={k} ref={(el) => { refs.current[i] = el; }} type="button" role="tab" id={"pl-tab-" + k} aria-controls={"pl-panel-" + k} aria-selected={active === k} tabIndex={active === k ? 0 : -1}
            className="pl-tab" onClick={() => onPick(k)} onKeyDown={(e) => key(e, i)}>
            <span className="pl-tab-name">{TITLE[k]}<span className="pl-tab-count">{n}</span></span>
            <span className="pl-tab-note">{TAB_NOTE[k]}</span>
          </button>
        );
      })}
    </div>
  );
}

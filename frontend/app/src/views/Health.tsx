import { useEffect, useState } from "react";
import { loadLast, runAnalysis } from "../lib";
import { Banner, Button, Card, Checkbox, Field, MoneyInput, PageHeader, TextInput } from "../ui";
import { formatDate, formatNumber } from "../format";
import { gradeFor } from "../charts";
import { Disclaimer, HealthResults, LoadingBody, ProfileMissing, RunBanners, partlyLine, useSaved } from "./analysisShared";
import { EmptyState } from "../ui";
import "./health.css";

type Money = number | null;
type Form = { income: Money; expenses: Money; savings: Money; debts: Money; payment: Money; credit: string; unknown: boolean };

const fromProfile = (p: any): Form => ({
  income: p.monthly_income ?? null, expenses: p.monthly_expenses ?? null, savings: p.existing_savings ?? null,
  debts: p.existing_debts ?? null, payment: p.monthly_debt_payment ?? null,
  credit: p.credit_score ? String(p.credit_score) : "", unknown: !p.credit_score,
});

export function Health() {
  const { data, refresh } = useSaved();
  const [form, setForm] = useState<Form | null>(null);
  const [shown, setShown] = useState<any>(null);       // the response on screen: a saved run or a what-if
  const [busy, setBusy] = useState<"saved" | "whatif" | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { if (data?.profile && !form) setForm(fromProfile(data.profile)); }, [data, form]);

  if (!data) return <><PageHeader title="Financial health" /><LoadingBody /></>;
  const { profile, last } = data;
  const sub = "See your score on saved numbers, or try a what-if. A what-if never changes your saved profile.";
  if (!profile) return <><PageHeader title="Financial health" subtitle={sub} /><ProfileMissing /></>;
  const f = form ?? fromProfile(profile);
  const set = (patch: Partial<Form>) => setForm({ ...f, ...patch });

  const savedHl = last.results?.health || null;
  const savedResp = last.found && savedHl ? { results: last.results, status: last.status, stale: last.stale, section_status: last.section_status, snapshot: last.snapshot, is_scenario: false, completed_at: last.completed_at } : null;
  const resp = shown ?? savedResp;
  const hl = resp?.results?.health || null;
  const scenario = !!resp?.is_scenario;
  const dateText = !scenario && (resp?.completed_at || last.completed_at) ? formatDate(resp?.completed_at || last.completed_at) : undefined;

  async function runSaved() {
    setBusy("saved"); setErr(null);
    const r = await runAnalysis("health");
    setBusy(null);
    if (!r.ok) { setErr(r.error); return; }
    setShown(r.data);
    await loadLast(true);
    await refresh();
  }

  async function runWhatIf() {
    setErr(null);
    const bad: string[] = [];
    const sc: Record<string, unknown> = {};
    const need: [Money, string, string][] = [[f.income, "monthly_income", "Monthly income"], [f.expenses, "monthly_expenses", "Monthly expenses"], [f.savings, "existing_savings", "Savings"], [f.debts, "existing_debts", "Total debt"]];
    for (const [v, k, label] of need) { if (v === null) bad.push(label); else sc[k] = String(v); }
    if (f.payment === null) {
      if (profile.monthly_debt_payment !== null && profile.monthly_debt_payment !== undefined) bad.push("Monthly debt payments (enter 0 if you have none; a what-if cannot clear a saved payment)");
    } else sc.monthly_debt_payment = String(f.payment);
    let credit: number | null = null;
    if (!f.unknown && f.credit.trim() !== "") {
      credit = Number(f.credit.replace(/,/g, ""));
      if (!Number.isInteger(credit) || credit < 300 || credit > 900) bad.push("Credit score (300 to 900)");
    }
    if (bad.length) { setErr("Check these amounts: " + bad.join(", ")); return; }
    sc.credit_score = credit;                      // explicit null = unknown
    setBusy("whatif");
    const r = await runAnalysis("health", sc);
    setBusy(null);
    if (!r.ok) { setErr(r.error); return; }
    setShown(r.data);
  }

  const whatIfScore = scenario && typeof hl?.overall_score === "number" ? hl : null;
  const whatIf = (
    <Card title="Try a what-if" id="what-if">
      <p className="an-card-sub">Change any number and see the score it would give. The numbers start from your saved profile.</p>
      <form className="hl-form" noValidate onSubmit={(e) => e.preventDefault()}>
        <Field label="Monthly income" id="w_income"><MoneyInput value={f.income} onChange={(v) => set({ income: v })} inputMode="numeric" autoComplete="off" /></Field>
        <Field label="Monthly expenses" id="w_expenses"><MoneyInput value={f.expenses} onChange={(v) => set({ expenses: v })} inputMode="numeric" autoComplete="off" /></Field>
        <Field label="Savings" id="w_savings"><MoneyInput value={f.savings} onChange={(v) => set({ savings: v })} inputMode="numeric" autoComplete="off" /></Field>
        <Field label="Total debt" id="w_debts"><MoneyInput value={f.debts} onChange={(v) => set({ debts: v })} inputMode="numeric" autoComplete="off" /></Field>
        <Field label="Monthly debt payments" id="w_payment"><MoneyInput value={f.payment} onChange={(v) => set({ payment: v })} inputMode="numeric" autoComplete="off" /></Field>
        <div>
          <Field label="Credit score" id="w_credit" hint="Between 300 and 900.">
            <TextInput type="number" min={300} max={900} step={1} inputMode="numeric" value={f.credit} disabled={f.unknown} onChange={(e) => set({ credit: e.target.value })} />
          </Field>
          <Checkbox id="w_unknown" label="I don't know my credit score" checked={f.unknown} onChange={(e) => set({ unknown: e.target.checked })} />
        </div>
      </form>
      <div aria-live="polite">{err ? <div className="hl-err"><Banner kind="bad">{err}</Banner></div> : null}</div>
      <div className="hl-actions">
        <Button loading={busy === "whatif"} loadingLabel="Working…" disabled={busy !== null} onClick={runWhatIf}>Try this what-if</Button>
        <span className="hl-keep">Your saved profile stays as it is.</span>
      </div>
      <div aria-live="polite">
        {whatIfScore ? (
          <div className="hl-result">
            <p>What-if score <strong>{formatNumber(whatIfScore.overall_score)} ({whatIfScore.grade || gradeFor(whatIfScore.overall_score)})</strong></p>
            <p className="an-muted">{typeof savedHl?.overall_score === "number" ? `Your saved score stays ${formatNumber(savedHl.overall_score)} (${savedHl.grade || gradeFor(savedHl.overall_score)}).` : "You have no saved score yet."}</p>
            <Button variant="ghost" size="sm" onClick={() => setShown(null)}>Show my saved result</Button>
          </div>
        ) : null}
      </div>
    </Card>
  );

  const action = (
    <Button variant={hl ? "secondary" : "primary"} loading={busy === "saved"} loadingLabel="Working…" disabled={busy !== null} onClick={runSaved}>Analyse saved profile</Button>
  );

  return (
    <>
      <PageHeader title="Financial health" subtitle={sub} action={action} status={resp ? partlyLine(resp) : undefined} />
      <div className="an-stack">
        {resp ? <RunBanners resp={resp} /> : null}
        {!hl ? (
          <>
            <EmptyState title="No saved health analysis yet" illustration="ledger">
              <p>{resp ? "No health result was returned." : "Run it on your saved profile with the button at the top, or try a what-if below."}</p>
            </EmptyState>
            {whatIf}
          </>
        ) : (
          <HealthResults hl={hl} dateText={dateText} between={whatIf} />
        )}
        <Disclaimer />
      </div>
    </>
  );
}

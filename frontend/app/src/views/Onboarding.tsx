import { useState, type FormEvent } from "react";
import { api, state } from "../lib";
import { Banner, Button, Field, PageHeader, Select, TextInput, Textarea } from "../ui";
import { Section, SectionCard } from "./money/common";

type Draft = { age: number | null; employment_type: string | null; monthly_income: string | null; monthly_expenses: string | null; existing_savings: string | null; existing_investments: string | null; existing_debts: string | null; monthly_debt_payment: string | null; reserve_months: number | null; monthly_reserve_funding: string | null; credit_score: number | null; monthly_credit_spend: string | null; financial_goals: string[] | null };
const steps = ["monthly_money", "balances", "personal_details", "credit", "goals", "investment_preferences"];
const titles = ["Monthly money", "Savings and reserves", "About you", "Credit", "Goals", "Create your profile"];
const moneyFields = new Set(["monthly_income", "monthly_expenses", "monthly_debt_payment", "existing_savings", "existing_investments", "existing_debts", "monthly_reserve_funding"]);
const options = (items: [string, string][]) => [{ value: "", label: "Choose one" }, ...items.map(([value, label]) => ({ value, label }))];
function firstStep(p: any) { const i = steps.findIndex((s) => !p.completed_essential_steps.includes(s) && !p.completed_optional_sections.includes(s) && !p.skipped_optional_sections.includes(s)); return i < 0 ? 5 : i; }

export function Onboarding({ initial }: { initial: any }) {
  const [progress, setProgress] = useState(initial);
  const [draft, setDraft] = useState<Draft>(initial.draft_essentials);
  const [step, setStep] = useState(() => firstStep(initial));
  const [credit, setCredit] = useState(initial.draft_essentials.monthly_credit_spend ?? ""); const [score, setScore] = useState(initial.draft_essentials.credit_score == null ? "" : String(initial.draft_essentials.credit_score)); const [goals, setGoals] = useState((initial.draft_essentials.financial_goals ?? []).join(", "));
  const [risk, setRisk] = useState(""); const [horizon, setHorizon] = useState("");
  const [message, setMessage] = useState(""); const [busy, setBusy] = useState(false); const [conflict, setConflict] = useState<any>(null);
  const set = (key: keyof Draft, value: string) => setDraft((d) => ({ ...d, [key]: value === "" ? null : key === "age" || key === "reserve_months" ? Number(value) : value }));
  const field = (key: keyof Draft, label: string, required = false, hint?: string) => <Field label={label} id={key} required={required} optional={!required} hint={hint}><TextInput inputMode={key === "age" || key === "reserve_months" ? "numeric" : "decimal"} value={draft[key] === null ? "" : String(draft[key])} onChange={(e) => set(key, e.target.value)} /></Field>;
  async function save(skip = false) {
    if (busy || conflict) return;
    setMessage("");
    for (const key of moneyFields) { const v = draft[key as keyof Draft]; if (v !== null && (!/^\d{1,12}(\.\d{1,2})?$/.test(String(v)) || (BigInt(String(v).split(".")[0]) * 100n + BigInt((String(v).split(".")[1] || "").padEnd(2, "0"))) > 10000000000000n)) { setMessage("Enter valid amounts with up to two decimal places."); return; } }
    if (step === 0 && (draft.monthly_income === null || draft.monthly_expenses === null)) { setMessage("Enter your monthly income and expenses. Use 0 if you have no income (for example, a student) or no expenses."); return; }
    if (draft.reserve_months !== null && (!Number.isInteger(draft.reserve_months) || draft.reserve_months < 0 || draft.reserve_months > 36)) { setMessage("Reserve months must be from 0 to 36."); return; }
    if (step === 2 && (draft.age === null || !Number.isInteger(draft.age) || draft.age < 18 || draft.age > 80 || !draft.employment_type)) { setMessage("Enter your age from 18 to 80 and choose your employment."); return; }
    if (step === 3 && !skip && score.trim() && (!/^\d+$/.test(score.trim()) || Number(score) < 300 || Number(score) > 900)) { setMessage("Enter a credit score from 300 to 900, or leave it unknown."); return; }
    if (step === 3 && !skip && credit.trim() && (!/^\d{1,12}(\.\d{1,2})?$/.test(credit) || (BigInt(credit.split(".")[0]) * 100n + BigInt((credit.split(".")[1] || "").padEnd(2, "0"))) > 10000000000000n)) { setMessage("Enter valid amounts with up to two decimal places."); return; }
    const goalList = goals.split(",").map((s: string) => s.trim()).filter(Boolean);
    if (step === 4 && !skip && goalList.length > 20) { setMessage("Keep it to 20 goals or fewer."); return; }
    const nextDraft = { ...draft, ...(step === 3 && !skip ? { credit_score: score.trim() ? Number(score) : null, monthly_credit_spend: credit.trim() || null } : {}), ...(step === 4 && !skip ? { financial_goals: goalList } : {}) };
    const essential = [...progress.completed_essential_steps]; const completed = [...progress.completed_optional_sections]; const skipped = [...progress.skipped_optional_sections];
    const id = steps[step];
    if (step < 3 && !essential.includes(id)) essential.push(id);
    if (step === 3 || step === 4) { const target = skip ? skipped : completed; const other = skip ? completed : skipped; const index = other.indexOf(id); if (index >= 0) other.splice(index, 1); if (!target.includes(id)) target.push(id); }
    setBusy(true);
    const r = await api("/profile/onboarding", { method: "PUT", body: { schema_version: 1, expected_revision: progress.revision, completed_essential_steps: essential, completed_optional_sections: completed, skipped_optional_sections: skipped, draft_essentials: nextDraft } });
    if (r.status === 409) {
      const latest = await api("/profile/onboarding");
      if (latest.ok) { setProgress(latest.data); setConflict(latest.data); setMessage("Progress changed elsewhere. The latest saved progress was reloaded; your current edits are still shown. Review them before saving again."); }
      else setMessage("Progress changed elsewhere. Could not reload the latest draft; try again later.");
      setBusy(false); return;
    }
    if (!r.ok) { setMessage(r.error || "Could not save progress."); setBusy(false); return; }
    setProgress(r.data); setDraft(r.data.draft_essentials); setStep(Math.min(step + 1, 5)); setBusy(false);
  }
  async function create(e: FormEvent) {
    e.preventDefault(); if (step !== 5) { void save(); return; }
    if (!risk || !horizon) { setMessage("Choose your risk comfort and time horizon to create your profile."); return; }
    setBusy(true); setMessage("");
    const r = await api("/profile", { method: "POST", body: { age: draft.age, employment_type: draft.employment_type, monthly_income: draft.monthly_income, monthly_expenses: draft.monthly_expenses, existing_savings: draft.existing_savings, existing_investments: draft.existing_investments, existing_debts: draft.existing_debts, monthly_debt_payment: draft.monthly_debt_payment, monthly_credit_spend: draft.monthly_credit_spend, credit_score: draft.credit_score, financial_goals: draft.financial_goals ?? [], top_spend_categories: [], risk_tolerance: risk, investment_horizon: horizon } });
    setBusy(false); if (!r.ok) { setMessage(r.error || "Could not create your profile."); return; } state.profile = r.data; location.hash = "#/dashboard";
  }
  return <><PageHeader title="Your profile" subtitle="Start with what you know. Blank amounts stay unknown." /><form className="mn-main" aria-label="Your profile" onSubmit={create} noValidate><SectionCard><div className="mn-cardhead"><p className="mn-note">Step {step + 1} of 6</p>{message && <Banner kind="warn">{message}</Banner>}{conflict && <div className="mn-stack-sm"><p>Choose which draft to continue with. Keeping your edits will replace the latest saved draft when you save again.</p><Button type="button" variant="secondary" onClick={() => { setDraft(conflict.draft_essentials); setCredit(conflict.draft_essentials.monthly_credit_spend ?? ""); setScore(conflict.draft_essentials.credit_score == null ? "" : String(conflict.draft_essentials.credit_score)); setGoals((conflict.draft_essentials.financial_goals ?? []).join(", ")); setStep(firstStep(conflict)); setConflict(null); setMessage("Latest draft loaded."); }}>Use latest draft</Button><Button type="button" variant="ghost" onClick={() => { setConflict(null); setMessage("Your edits are ready to review and save."); }}>Keep my edits</Button></div>}</div><Section id="onboarding-step" title={titles[step]} hint={step === 3 || step === 4 ? "Optional. Your progress is saved when you continue." : "Your progress is saved when you continue."}><div className="mn-grid">
    {step === 0 && <>{field("monthly_income", "Monthly income", true, "Enter 0 if you have no income right now, for example as a student.")}{field("monthly_expenses", "Monthly expenses", true, "Everyday spending such as rent, food, bills and travel. Leave out loan EMIs.")}{field("monthly_debt_payment", "Monthly debt payments", false, "Loan EMIs and card minimums.")}</>}
    {step === 1 && <>{field("existing_savings", "Savings")}{field("existing_investments", "Existing investments")}{field("existing_debts", "Total outstanding debt")}<p className="mn-note">Optional. A blank savings, investments or debt amount is counted as 0 when we run your analysis, and the results say which figures that affects. Enter 0 if you have none.</p>{field("reserve_months", "Reserve target in months (recorded for planning; the calculation uses 6 months)")}{field("monthly_reserve_funding", "Monthly reserve funding (recorded for planning; the calculation derives its own top-up)")}</>}
    {step === 2 && <>{field("age", "Age", true)}<Field label="Employment" id="employment_type" required><Select value={draft.employment_type || ""} onChange={(e) => set("employment_type", e.target.value)} options={options([["salaried", "Salaried"], ["self_employed", "Self-employed"], ["business", "Business"], ["student", "Student"], ["retired", "Retired"], ["other", "Other"]])} /></Field></>}
    {step === 3 && <><Field label="Monthly credit-card spend" id="monthly_credit_spend" optional><TextInput value={credit} onChange={(e) => setCredit(e.target.value)} inputMode="decimal" /></Field><Field label="Credit score" id="credit_score" optional><TextInput value={score} onChange={(e) => setScore(e.target.value)} inputMode="numeric" />{!score.trim() && <span>Unknown</span>}</Field></>}
    {step === 4 && <Field label="Financial goals" id="financial_goals" optional hint="Separate goals with commas."><Textarea value={goals} onChange={(e) => setGoals(e.target.value)} /></Field>}
    {step === 5 && <><Field label="Risk comfort" id="risk_tolerance" required><Select value={risk} onChange={(e) => setRisk(e.target.value)} options={options([["low", "Low"], ["moderate", "Moderate"], ["high", "High"], ["very_high", "Very high"]])} /></Field><Field label="Time horizon" id="investment_horizon" required><Select value={horizon} onChange={(e) => setHorizon(e.target.value)} options={options([["short", "Short (under 3 years)"], ["medium", "Medium (3 to 7 years)"], ["long", "Long (7+ years)"]])} /></Field></>}
  </div></Section><div className="mn-savebar">{step > 0 && <Button type="button" variant="ghost" onClick={() => setStep(step - 1)}>Back</Button>}{(step === 3 || step === 4) && <Button type="button" variant="ghost" disabled={busy} onClick={() => void save(true)}>Skip this section</Button>}<Button type="submit" variant="primary" loading={busy} disabled={!!conflict}>{step === 5 ? "Create profile" : "Save and continue"}</Button></div></SectionCard></form></>;
}




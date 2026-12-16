import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { api, loadProfile, state } from "../lib";
import { formatDate } from "../format";
import { Banner, Button, Checkbox, EmptyState, Field, Icon, LinkButton, PageHeader, Select, SkeletonRows, TextInput, Textarea, toast } from "../ui";
import { Ledger } from "../ui";
import { Section, SectionCard, declared, focusFirst, todayISO, useIsMounted } from "./money/common";
import "./money/money.css";
import "./money/profile.css";
import { Onboarding } from "./Onboarding";

type Form = {
  age: string; employment: string; risk: string; horizon: string;
  income: string | null; expenses: string | null; debtPay: string | null; creditSpend: string | null;
  savings: string | null; investments: string | null; debts: string | null;
  score: string; unknown: boolean; asOf: string; source: string;
  goals: string; cats: string;
};

type Loaded = { profile: any | null; latest: any | null; goals: any[] | null };

const EMPLOYMENT = [{ value: "", label: "Choose one" }, { value: "salaried", label: "Salaried" }, { value: "self_employed", label: "Self-employed" }, { value: "business", label: "Business" }, { value: "student", label: "Student" }, { value: "retired", label: "Retired" }, { value: "other", label: "Other" }];
const RISK = [{ value: "", label: "Choose one" }, { value: "low", label: "Low" }, { value: "moderate", label: "Moderate" }, { value: "high", label: "High" }, { value: "very_high", label: "Very high" }];
const HORIZON = [{ value: "", label: "Choose one" }, { value: "short", label: "Short (under 3 years)" }, { value: "medium", label: "Medium (3 to 7 years)" }, { value: "long", label: "Long (7+ years)" }];
const SOURCES = ["Bank app", "Credit bureau website", "Card statement", "Other"];

const MONEY_RE = /^\d{1,14}(\.\d{1,2})?$/;
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
const rupees = (paise: unknown): string | null => {
  if (typeof paise !== "number" || !Number.isSafeInteger(paise)) return null;
  const value = BigInt(paise);
  // Whole rupees show as "85000" (no ".00"); a figure with paise keeps them exactly.
  return value % 100n === 0n ? `${value / 100n}` : `${value / 100n}.${String(value % 100n).padStart(2, "0")}`;
};
function ProfileMoney({ value, onChange }: { value: string | null; onChange: (v: string | null) => void }) {
  // Indian grouping for the whole-rupee part (1,20,000.00); the decimals stay exactly as typed.
  const display = (value ?? "").replace(/^(\d+)/, (digits) => new Intl.NumberFormat("en-IN", { useGrouping: true, maximumFractionDigits: 0 }).format(Number(digits)));
  return <TextInput inputMode="decimal" autoComplete="off" value={display} onChange={(e) => { const raw = e.target.value.replace(/,/g, ""); onChange(raw === "" ? null : raw); }} />;
}
const words = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

const FIELD_FOR: Record<string, string> = {
  age: "age", employment_type: "employment_type", risk_tolerance: "risk_tolerance", investment_horizon: "investment_horizon",
  monthly_income: "monthly_income", monthly_expenses: "monthly_expenses", existing_savings: "existing_savings",
  existing_investments: "existing_investments", existing_debts: "existing_debts", monthly_debt_payment: "monthly_debt_payment",
  monthly_credit_spend: "monthly_credit_spend", credit_score: "credit_score",
};
const ORDER = ["age", "employment_type", "risk_tolerance", "investment_horizon", "monthly_income", "monthly_expenses", "monthly_debt_payment",
  "monthly_credit_spend", "existing_savings", "existing_investments", "existing_debts", "credit_score", "credit_asof", "credit_source", "financial_goals", "top_spend_categories"];

function toForm(p: any | null, latest: any | null): Form {
  if (!p) {
    return { age: "", employment: "", risk: "", horizon: "", income: null, expenses: null, debtPay: null, creditSpend: null, savings: null, investments: null, debts: null,
      score: "", unknown: false, asOf: "", source: "", goals: "", cats: "" };
  }
  const score = p.credit_score ? String(p.credit_score) : "";
  // The dated entry belongs to this score only when the numbers agree.
  const same = !!score && latest && latest.score === p.credit_score;
  return {
    age: p.age ? String(p.age) : "", employment: p.employment_type || "", risk: p.risk_tolerance || "", horizon: p.investment_horizon || "",
    income: rupees(p.monthly_income_paise), expenses: rupees(p.monthly_expenses_paise),
    debtPay: rupees(p.monthly_debt_payment_paise),
    creditSpend: rupees(p.monthly_credit_spend_paise), savings: rupees(p.existing_savings_paise),
    investments: rupees(p.existing_investments_paise), debts: rupees(p.existing_debts_paise),
    score, unknown: !score, asOf: same ? latest.as_of || "" : "", source: same ? latest.bureau_label || "" : "",
    goals: (p.financial_goals || []).join(", "), cats: (p.top_spend_categories || []).join(", "),
  };
}

async function loadAll(): Promise<Loaded> {
  const [profile, manual, goals] = await Promise.all([loadProfile(true), api("/credit/manual"), api("/goals")]);
  return {
    profile, latest: manual.ok ? manual.data.latest : null,
    goals: goals.ok && Array.isArray(goals.data) ? goals.data.filter((g: any) => !g.data?.archived) : null,
  };
}

/** Plain sentence for a failed progress request. Never shows a raw HTTP or "Not Found" message. */
function friendlyProgressError(r: { status: number; error: string | null }, purpose: "load" | "save" = "load"): string {
  if (r.status === 401) return purpose === "save" ? "please sign in again" : "Please sign in again to load your progress.";
  if (r.status === 404) return purpose === "save" ? "this server does not support progress tracking yet" : "Progress tracking is not available on this server yet. Your profile is still shown.";
  return purpose === "save" ? "the server did not accept the update" : "Progress could not be loaded. Your profile is still shown.";
}

export function Profile() {
  const mounted = useIsMounted();
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [form, setForm] = useState<Form>(() => toForm(null, null));
  const [base, setBase] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [banner, setBanner] = useState<{ kind: "ok" | "warn" | "bad"; lead?: string; text: string; action?: "reload" | "credit" } | null>(null);
  const [busy, setBusy] = useState(false);
  const [savedRev, setSavedRev] = useState<number | null>(null);
  const timer = useRef<number>(0);
  const [progress, setProgress] = useState<any>(null);
  const [progressError, setProgressError] = useState<string | null>(null);
  const [progressRetryable, setProgressRetryable] = useState(true);

  const init = useCallback(async () => {
    const [l, progressResult] = await Promise.all([loadAll(), api("/profile/onboarding")]);
    if (progressResult.ok) { setProgress(progressResult.data); setProgressError(null); }
    else { setProgressError(friendlyProgressError(progressResult)); setProgressRetryable(progressResult.status !== 404); }
    if (!mounted.current) return;
    const f = toForm(l.profile, l.latest);
    setLoaded(l); setForm(f); setBase(JSON.stringify(f)); setErrors({}); setBanner(null);
  }, [mounted]);
  useEffect(() => { void init(); return () => window.clearTimeout(timer.current); }, [init]);

  const p = loaded?.profile ?? null;
  const needs: string[] = (p && p.needs_reentry) || [];
  const dirty = useMemo(() => JSON.stringify(form) !== base, [form, base]);
  const set = <K extends keyof Form>(k: K, v: Form[K]) => setForm((f) => ({ ...f, [k]: v }));

  // Values that could not be verified after a data update come back empty: say so on the field itself.
  useEffect(() => {
    if (!needs.length) return;
    const next: Record<string, string> = {};
    for (const n of needs) { const id = FIELD_FOR[n]; if (id) next[id] = "Enter this again. It could not be verified."; }
    setErrors(next);
  }, [loaded]); // eslint-disable-line react-hooks/exhaustive-deps

  function validate(): Record<string, string> {
    const e: Record<string, string> = {};
    const age = form.age.trim();
    if (!/^\d+$/.test(age) || Number(age) < 18 || Number(age) > 80) e.age = "Enter your age, from 18 to 80.";
    if (!form.employment) e.employment_type = "Choose one.";
    if (!form.risk) e.risk_tolerance = "Choose how much risk you are comfortable with.";
    if (!form.horizon) e.investment_horizon = "Choose how long you plan to invest.";
    if (form.income === null || Number(form.income) < 0) e.monthly_income = "Enter your monthly income (0 if you have none).";
    if (form.expenses === null) e.monthly_expenses = "Enter your monthly expenses. Use 0 if there are none.";
    for (const [k, v] of [["monthly_income", form.income], ["monthly_expenses", form.expenses], ["existing_savings", form.savings], ["existing_investments", form.investments],
      ["existing_debts", form.debts], ["monthly_debt_payment", form.debtPay], ["monthly_credit_spend", form.creditSpend]] as const) {
      if (v !== null && !e[k] && !MONEY_RE.test(String(v))) e[k] = "Use digits with up to 2 decimals.";
      if (v !== null && !e[k]) {
        const [whole, fractional = ""] = v.split(".");
        if (BigInt(whole) * 100n + BigInt(fractional.padEnd(2, "0")) > 10000000000000n)
          e[k] = "Enter an amount no greater than ₹1,00,00,00,00,000.";
      }
    }
    if (!form.unknown && form.score.trim() !== "") {
      const s = Number(form.score);
      if (!/^\d+$/.test(form.score.trim()) || s < 300 || s > 900) e.credit_score = "Enter a score from 300 to 900, or tick the box if you don't know it.";
      if (form.asOf && form.asOf > todayISO()) e.credit_asof = "The date can't be in the future.";
      if (form.source.trim().length > 40) e.credit_source = "Keep this to 40 characters.";
    }
    if (words(form.goals).length > 20) e.financial_goals = "Keep it to 20 goals or fewer.";
    if (words(form.cats).length > 20) e.top_spend_categories = "Keep it to 20 categories or fewer.";
    return e;
  }

  async function submit(ev: FormEvent) {
    ev.preventDefault();
    if (busy) return;
    window.clearTimeout(timer.current);
    setBanner(null);
    const e = validate();
    setErrors(e);
    if (Object.keys(e).length) {
      setBanner({ kind: "bad", text: "Please check: " + Object.keys(e).map((id) => id.replace(/_/g, " ")).join(", ") + ". They are marked below." });
      const first = ORDER.find((id) => e[id]);
      window.requestAnimationFrame(() => focusFirst(first ? [first] : []));
      return;
    }
    const score = form.unknown || form.score.trim() === "" ? null : Number(form.score);
    const body: Record<string, unknown> = {
      age: Number(form.age), employment_type: form.employment, risk_tolerance: form.risk, investment_horizon: form.horizon,
      monthly_income: String(form.income), monthly_expenses: String(form.expenses), existing_savings: form.savings,
      existing_investments: form.investments, existing_debts: form.debts,
      monthly_debt_payment: form.debtPay === null ? null : String(form.debtPay),
      monthly_credit_spend: form.creditSpend,
      credit_score: score, financial_goals: words(form.goals), top_spend_categories: words(form.cats),
    };
    if (p && p.revision) body.expected_revision = p.revision;
    setBusy(true);
    const r = await api("/profile", { method: "POST", body });
    if (!mounted.current) return;
    if (r.status === 409) {
      setBusy(false);
      setBanner({ kind: "warn", lead: "Changed elsewhere.", text: "Your profile was changed somewhere else. Reload to see the latest, then re-apply your edit.", action: "reload" });
      return;
    }
    if (!r.ok) { setBusy(false); setBanner({ kind: "bad", text: r.error || "The profile could not be saved." }); return; }
    state.profile = r.data;
    let progressWarning: string | null = null;
    if (progress) {
      const completed = new Set<string>(progress.completed_optional_sections);
      completed.add("investment_preferences");
      if (form.creditSpend !== null || score !== null) completed.add("credit");
      if (words(form.goals).length) completed.add("goals");
      const progressResult = await api("/profile/onboarding", { method: "PUT", body: {
        schema_version: 1, expected_revision: progress.revision,
        completed_essential_steps: ["personal_details", "monthly_money", "balances"],
        completed_optional_sections: [...completed],
        skipped_optional_sections: progress.skipped_optional_sections.filter((id: string) => !completed.has(id)),
        draft_essentials: progress.draft_essentials,
      } });
      if (progressResult.ok) setProgress(progressResult.data);
      else progressWarning = progressResult.status === 409
        ? "Your progress changed elsewhere, so the step list was not updated. Reload to reconcile it."
        : "Progress was not saved (" + friendlyProgressError(progressResult, "save") + ").";
    } else {
      progressWarning = "Progress tracking is not available right now, so the step list was not updated. Your profile is saved.";
    }
    state.last = null;

    // The score that drives Health and Credit is the one on the profile. A dated, sourced note of it goes to the credit log.
    const latest = loaded?.latest ?? null;
    const before = latest && latest.status !== "unknown" ? latest.score : null;
    const asOf = form.asOf || todayISO();
    const needsEntry = score !== before || (score !== null && !!form.asOf && form.asOf !== latest?.as_of);
    let creditNote: string | null = null;
    if (needsEntry) {
      const entry: Record<string, unknown> = { as_of: asOf };
      if (score !== null) entry.score = score;
      if (score !== null && form.source.trim()) entry.bureau_label = form.source.trim();
      const c = await api("/credit/manual", { method: "POST", body: entry });
      if (!c.ok) creditNote = c.error || "The dated entry could not be recorded.";
    }
    if (!mounted.current) return;
    // Reload what the server now holds, so the next save sends the revision just written and the next dated
    // credit comparison sees this save. Without this, a second save from the same page is refused as a conflict.
    const fresh = await loadAll();
    if (!mounted.current) return;
    setLoaded(fresh);
    setBusy(false);
    setSavedRev(r.data.revision);
    const f = toForm(r.data, score !== null ? { score, as_of: asOf, bureau_label: form.source.trim() } : null);
    setBase(JSON.stringify(f)); setForm(f);
    const notes = [progressWarning, creditNote ? "The dated credit entry was not recorded: " + creditNote + " You can add it on the Credit page." : null].filter(Boolean) as string[];
    if (notes.length) {
      setBanner({ kind: "warn", lead: "Profile saved.", text: notes.join(" "), action: creditNote ? "credit" : undefined });
      return;
    }
    toast("Profile saved.");
    setBanner({ kind: "ok", lead: "Saved.", text: "Your next analysis will use these numbers." });
    timer.current = window.setTimeout(() => { location.hash = "#/dashboard"; }, 700);
  }

  if (!loaded) {
    return (
      <>
        <PageHeader title="Your profile" subtitle="Everything else is calculated from these numbers. Leave a value blank if you do not know it. We do not guess." />
        <div aria-busy="true"><SkeletonRows rows={5} /></div>
      </>
    );
  }

  if (!p && progress) return <Onboarding initial={progress} />;

  const exists = !!p;
  const surplus = p && Number.isSafeInteger(p.monthly_income_paise) && Number.isSafeInteger(p.monthly_expenses_paise)
    ? p.monthly_income_paise - p.monthly_expenses_paise : null;
  const saveText = busy ? "Saving…" : savedRev !== null && !dirty ? "Saved. Revision " + savedRev + "." : dirty ? "You have unsaved changes." : exists ? "Revision " + p.revision + ". No changes yet." : "Nothing saved yet. Fill in the amounts, then save.";
  const err = (id: string) => errors[id];

  return (
    <>
      <PageHeader title="Your profile" subtitle="Everything else is calculated from these numbers. Leave a value blank if you do not know it. We do not guess." />
      {progressError ? <Banner kind="warn" action={progressRetryable ? <Button variant="ghost" size="sm" onClick={() => void init()}>Try again</Button> : undefined}>{progressError}</Banner> : null}
      {progress ? <p className="mn-note">Profile progress: {progress.completed_essential_steps.length} of 3 essential sections saved. {progress.completed_essential_steps.length < 3 ? "Complete the profile and save to continue." : "Your essential sections are saved."}</p> : null}
      {needs.length ? (
        <div className="pf-banner">
          <Banner kind="warn" lead="Some saved values need to be re-entered:">
            {needs.join(", ")}. They could not be verified after a data update, so analysis is paused until you enter them.
          </Banner>
        </div>
      ) : null}
      <div className="mn-layout">
        <form className="mn-main" onSubmit={submit} noValidate aria-label="Your profile">
          {banner ? (
            <Banner kind={banner.kind} lead={banner.lead}
              action={banner.action === "reload" ? <Button variant="ghost" size="sm" onClick={() => void init()}>Reload latest</Button>
                : banner.action === "credit" ? <LinkButton variant="ghost" size="sm" href="#/credit">Open Credit</LinkButton> : undefined}>
              {banner.text}
            </Banner>
          ) : null}
          <SectionCard>
            <Section id="s-about" title="About you" hint="Age, employment and horizon shape the plan. Risk comfort is one input only; it is not a full suitability assessment.">
              <div className="mn-grid">
                <Field label="Age" id="age" error={err("age")} required>
                  <TextInput inputMode="numeric" autoComplete="off" value={form.age} onChange={(e) => set("age", e.target.value.replace(/\D/g, "").slice(0, 3))} />
                </Field>
                <Field label="Employment" id="employment_type" error={err("employment_type")} required>
                  <Select options={EMPLOYMENT} value={form.employment} onChange={(e) => set("employment", e.target.value)} />
                </Field>
                <Field label="Risk comfort" id="risk_tolerance" error={err("risk_tolerance")} required>
                  <Select options={RISK} value={form.risk} onChange={(e) => set("risk", e.target.value)} />
                </Field>
                <Field label="Time horizon" id="investment_horizon" error={err("investment_horizon")} required>
                  <Select options={HORIZON} value={form.horizon} onChange={(e) => set("horizon", e.target.value)} />
                </Field>
              </div>
            </Section>

            <Section id="s-monthly" title="Monthly money" hint="What comes in and goes out in a typical month.">
              <div className="mn-grid">
                <Field label="Monthly income" id="monthly_income" error={err("monthly_income")} required>
                  <ProfileMoney value={form.income} onChange={(v) => set("income", v)} />
                </Field>
                <Field label="Monthly expenses" id="monthly_expenses" error={err("monthly_expenses")} required
                  hint="Everyday spending such as rent, food, bills and travel. Leave out loan EMIs; they go in the next box.">
                  <ProfileMoney value={form.expenses} onChange={(v) => set("expenses", v)} />
                </Field>
                <Field label="Monthly debt payments" id="monthly_debt_payment" error={err("monthly_debt_payment")} optional
                  hint="Loan EMIs and card minimums. Blank means not declared, so we cannot tell how much you can invest.">
                  <ProfileMoney value={form.debtPay} onChange={(v) => set("debtPay", v)} />
                </Field>
                <Field label="Monthly credit-card spend" id="monthly_credit_spend" error={err("monthly_credit_spend")} optional
                  hint="Leave blank if unknown. Enter 0 only if you have no card spending.">
                  <ProfileMoney value={form.creditSpend} onChange={(v) => set("creditSpend", v)} />
                </Field>
              </div>
            </Section>

            <Section id="s-balances" title="Balances" hint="What you hold and owe today.">
              <div className="mn-grid">
                <Field label="Savings" id="existing_savings" error={err("existing_savings")} optional>
                  <ProfileMoney value={form.savings} onChange={(v) => set("savings", v)} />
                </Field>
                <Field label="Existing investments" id="existing_investments" error={err("existing_investments")} optional>
                  <ProfileMoney value={form.investments} onChange={(v) => set("investments", v)} />
                </Field>
                <Field label="Total outstanding debt" id="existing_debts" error={err("existing_debts")} optional
                  hint="The balance you owe, not the monthly payment.">
                  <ProfileMoney value={form.debts} onChange={(v) => set("debts", v)} />
                </Field>
              </div>
              <p className="mn-note">Loans you want to pay down on a schedule are listed one by one on the <a href="#/planning">Plan page</a>. That list does not change this total.</p>
              <p className="mn-note">A blank balance is counted as 0 when your analysis runs. Enter 0 if you have none.</p>
              {p && Array.isArray(p.assumed_zero_inputs) && p.assumed_zero_inputs.length > 0 ? (
                <ul className="mn-note" aria-label="Balances counted as 0">
                  {p.assumed_zero_inputs.map((n: any) => <li key={n.field}>{n.effect}</li>)}
                </ul>
              ) : null}
            </Section>

            <Section id="s-credit" title="Credit score" hint="Self-reported, from the source you name. An unknown score stays unknown.">
              <div className="mn-grid">
                <Field label="Credit score (300 to 900)" id="credit_score" error={err("credit_score")}>
                  <TextInput inputMode="numeric" autoComplete="off" disabled={form.unknown} value={form.unknown ? "" : form.score}
                    onChange={(e) => set("score", e.target.value.replace(/\D/g, "").slice(0, 3))} />
                </Field>
                <Field label="As of" id="credit_asof" error={err("credit_asof")} hint={form.asOf ? formatDate(form.asOf) : "Leave blank to use today."}>
                  <TextInput type="date" max={todayISO()} disabled={form.unknown || form.score.trim() === ""} value={form.asOf} onChange={(e) => set("asOf", e.target.value)} />
                </Field>
                <Field label="Source" id="credit_source" error={err("credit_source")} optional>
                  <TextInput list="credit-sources" maxLength={40} disabled={form.unknown || form.score.trim() === ""} value={form.source} onChange={(e) => set("source", e.target.value)} />
                </Field>
                <datalist id="credit-sources">{SOURCES.map((s) => <option key={s} value={s} />)}</datalist>
                <div className="mn-span">
                  <Checkbox id="credit_unknown" label="I don't know my credit score" checked={form.unknown}
                    hint="Tick this if you haven't checked it. We leave the score out instead of guessing."
                    onChange={(e) => setForm((f) => ({ ...f, unknown: e.target.checked, score: e.target.checked ? "" : f.score }))} />
                </div>
              </div>
              <p className="mn-note">Saved here, it also becomes your latest dated entry on <a href="#/credit">Credit</a>.</p>
            </Section>

            <Section id="s-goals" title="Goals and spending" hint="Separate items with commas. They guide the advice.">
              <div className="mn-grid mn-grid-wide">
                <Field label="Financial goals" id="financial_goals" error={err("financial_goals")} optional>
                  <Textarea rows={2} value={form.goals} onChange={(e) => set("goals", e.target.value)} />
                </Field>
                <Field label="Top spending categories" id="top_spend_categories" error={err("top_spend_categories")} optional>
                  <Textarea rows={2} value={form.cats} onChange={(e) => set("cats", e.target.value)} />
                </Field>
              </div>
              {loaded.goals ? (
                <div className="mn-stack-sm">
                  <h3 className="mn-form-title">Goals with a target and a date</h3>
                  {loaded.goals.length ? (
                    <ul className="mn-list">
                      {loaded.goals.slice(0, 5).map((g) => (
                        <li key={g.id}>
                          <div className="mn-list-row">
                            <div className="mn-list-main">
                              <div className="mn-list-name">{g.data.label}</div>
                              <div className="mn-list-sub">{declared(g.data.target_paise)} by {formatDate(g.data.target_date)}</div>
                            </div>
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : <p className="mn-note-2">None yet. Dated goals with a target amount are set up in Plan.</p>}
                  <p><a href="#/planning">{loaded.goals.length ? "Edit goals in Plan" : "Add a goal in Plan"}</a></p>
                </div>
              ) : null}
            </Section>

            <div className="mn-savebar">
              <p className="mn-savebar-text" role="status">{saveText}</p>
              <Button type="submit" variant="primary" loading={busy} loadingLabel="Saving…">{exists ? "Save changes" : "Save profile"}</Button>
            </div>
          </SectionCard>
        </form>

        <aside className="mn-rail" aria-labelledby="rail-h">
          <div>
            <h2 id="rail-h" className="mn-rail-title">What these numbers drive</h2>
            <ul className="mn-drives">
              <li><div className="mn-drives-from">Income and expenses</div><div className="mn-drives-to"><Icon name="arrow" size={16} /><a href="#/dashboard">Monthly surplus and what you can invest</a></div></li>
              <li><div className="mn-drives-from">Savings, debt and payments</div><div className="mn-drives-to"><Icon name="arrow" size={16} /><a href="#/health">Your health score</a></div></li>
              <li><div className="mn-drives-from">Age, risk comfort and horizon</div><div className="mn-drives-to"><Icon name="arrow" size={16} /><a href="#/portfolio">Your suggested split</a></div></li>
              <li><div className="mn-drives-from">Credit score and card spend</div><div className="mn-drives-to"><Icon name="arrow" size={16} /><a href="#/credit">Card matches</a></div></li>
            </ul>
            <p className="mn-note pf-rail-note">The AI explains these results. It can&apos;t change them.</p>
          </div>
          {exists ? (
            <div>
              <h2 className="mn-rail-title">Saved now</h2>
              <Ledger caption="What is saved on your profile" rows={[
                { label: "Left after everyday expenses", value: surplus === null ? "Not provided" : declared(surplus) },
                { label: "Credit score", value: p.credit_score ? String(p.credit_score) : "Not provided" },
                { label: "Profile revision", value: String(p.revision) },
              ]} />
            </div>
          ) : (
            <EmptyState as="h2" title="Nothing saved yet" framed={false}>
              <p>Once you save, this shows your monthly surplus and the score on file.</p>
            </EmptyState>
          )}
        </aside>
      </div>
    </>
  );
}


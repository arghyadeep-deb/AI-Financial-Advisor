// Tax tab on Reports: an educational FY 2026-27 old vs new regime estimate from tax details the owner types in.
// Pilot preview only (the server answers 404 when PILOT_PREVIEW_FEATURES is off). Nothing is filed or shared.
import { useEffect, useState, type FormEvent } from "react";
import { api } from "../../lib";
import { Banner, Button, Card, Checkbox, Field, SkeletonRows, Table, TextInput } from "../../ui";
import { formatPaiseExact } from "../../format";
import { badAmount, newKey, paiseToRupees, rupeesToPaise } from "../household/common";

type MoneyKey = "annual_salary_paise" | "other_income_paise" | "hra_exemption_paise" | "home_loan_interest_paise"
  | "section_80c_paise" | "nps_80ccd1b_paise" | "health_self_paise" | "health_parents_paise";

const MONEY: { key: MoneyKey; label: string; hint: string; optional?: boolean }[] = [
  { key: "annual_salary_paise", label: "Gross salary for the year (₹)", hint: "Before tax and PF are cut. Your payslip or Form 16 shows it." },
  { key: "other_income_paise", label: "Other income for the year (₹)", hint: "Bank and FD interest, for example.", optional: true },
  { key: "section_80c_paise", label: "Already put into 80C this year (₹)", hint: "EPF, PPF, ELSS, life insurance premium, home loan principal, children's tuition fees.", optional: true },
  { key: "nps_80ccd1b_paise", label: "Extra NPS contribution, 80CCD(1B) (₹)", hint: "Your own NPS payments beyond 80C.", optional: true },
  { key: "health_self_paise", label: "Health insurance for you and family (₹)", hint: "Premium paid this year, 80D.", optional: true },
  { key: "health_parents_paise", label: "Health insurance for parents (₹)", hint: "Premium paid this year, 80D.", optional: true },
  { key: "hra_exemption_paise", label: "HRA exemption (₹)", hint: "The exempt part of your HRA, from your payslip or Form 16. Old regime only.", optional: true },
  { key: "home_loan_interest_paise", label: "Home loan interest, house you live in (₹)", hint: "Old regime only, up to ₹2,00,000.", optional: true },
];

type Form = Record<MoneyKey, string> & { age: string; parents_senior: boolean };

function toForm(inputs: any, prefill: any): Form {
  const src = inputs || prefill || {};
  const f = Object.fromEntries(MONEY.map(({ key }) => [key, paiseToRupees(src[key])])) as Record<MoneyKey, string>;
  return { ...f, age: src.age ? String(src.age) : "", parents_senior: !!src.parents_senior };
}

const rs = (p: unknown) => formatPaiseExact(p).replace(/\.00$/, "");

export function TaxTab() {
  const [loaded, setLoaded] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState<Form | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState(newKey);

  useEffect(() => {
    void (async () => {
      const r = await api("/tax-suggestions");
      if (!r.ok) { setError(r.status === 404 ? "Tax suggestions are not available in this build." : r.error || "Could not load your tax details."); return; }
      setLoaded(r.data);
      setForm(toForm(r.data.inputs, r.data.prefill));
    })();
  }, []);

  if (error && !loaded) return <Banner kind="info">{error}</Banner>;
  if (!loaded || !form) return <div aria-busy="true"><SkeletonRows rows={4} /></div>;

  const fromProfile = loaded.state === "empty" && loaded.prefill?.annual_salary_paise;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!form) return;
    const next: Record<string, string> = {};
    const inputs: Record<string, unknown> = { parents_senior: form.parents_senior };
    for (const { key: k, optional } of MONEY) {
      const text = form[k].trim();
      if (!text) { if (!optional) next[k] = "Enter your gross salary for the year, or 0."; inputs[k] = 0; continue; }
      const paise = rupeesToPaise(text);
      if (paise === null) next[k] = badAmount; else inputs[k] = paise;
    }
    const age = Number(form.age);
    if (!/^\d{1,3}$/.test(form.age) || age < 18 || age > 120) next.age = "Enter your age in years, 18 or older.";
    else inputs.age = age;
    setErrors(next);
    if (Object.keys(next).length) return;
    setBusy(true); setError(null);
    const r = await api("/tax-suggestions", { method: "PUT", body: { expected_revision: loaded.revision, idempotency_key: key, inputs } });
    setBusy(false);
    if (!r.ok) {
      setError(r.status === 409 ? "Your tax details changed in another tab. Reload this page, then save again." : r.error || "Could not save. Please try again.");
      return;
    }
    setLoaded(r.data); setForm(toForm(r.data.inputs, null)); setKey(newKey());
  }

  const est = loaded.estimate;
  return (
    <div className="an-stack">
      <Banner kind="info">{loaded.label}</Banner>
      {est ? <Estimate est={est} /> : null}
      <Card title={loaded.state === "empty" ? "Your tax details" : "Change your tax details"}>
        <p className="an-card-sub">For FY 2026-27 (April 2026 to March 2027). Leave a box blank if it does not apply. Kept in your account and included in your data download.</p>
        {fromProfile ? <p className="an-muted">The salary box starts at your monthly income × 12 from your profile. Change it to your gross salary if that differs.</p> : null}
        <form className="rp-tax-form" onSubmit={(e) => void submit(e)} noValidate>
          <div className="rp-tax-grid">
            {MONEY.map(({ key: k, label, hint, optional }) => (
              <Field key={k} id={"tax-" + k} label={label} hint={hint} optional={optional} error={errors[k]}>
                <TextInput inputMode="decimal" autoComplete="off" value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
              </Field>
            ))}
            <Field id="tax-age" label="Your age" hint="60 or older changes the old-regime slabs and health insurance limit." error={errors.age}>
              <TextInput inputMode="numeric" autoComplete="off" value={form.age} onChange={(e) => setForm({ ...form, age: e.target.value.replace(/\D/g, "").slice(0, 3) })} />
            </Field>
          </div>
          <Checkbox label="A parent I pay health insurance for is 60 or older" checked={form.parents_senior} onChange={(e) => setForm({ ...form, parents_senior: e.target.checked })} />
          {error ? <Banner kind="bad">{error}</Banner> : null}
          <div><Button type="submit" variant="primary" loading={busy} loadingLabel="Working it out…">{loaded.state === "empty" ? "Work out my estimate" : "Save and update the estimate"}</Button></div>
        </form>
      </Card>
    </div>
  );
}

function Estimate({ est }: { est: any }) {
  if (est.status !== "estimate") {
    return <Card title="Estimate not available"><ul className="an-list">{(est.reasons || []).map((r: string, i: number) => <li key={i}>{r}</li>)}</ul></Card>;
  }
  const { old, new: nw } = est;
  const rows = [
    { label: "Income", n: nw.gross_income_paise, o: old.gross_income_paise },
    { label: "Deductions", n: nw.total_deductions_paise, o: old.total_deductions_paise },
    { label: "Taxable income", n: nw.taxable_income_paise, o: old.taxable_income_paise },
    { label: "Tax before rebate", n: nw.tax_before_rebate_paise, o: old.tax_before_rebate_paise },
    { label: "Rebate", n: nw.rebate_paise, o: old.rebate_paise },
    { label: "Cess (4%)", n: nw.cess_paise, o: old.cess_paise },
  ];
  const lower = est.lower_regime;
  return (
    <>
      <Card title="New regime or old regime" flush
        footer={<>Estimated tax for the year, rounded to the nearest ₹10. {lower === "same" ? "Both come out the same." : `The ${lower} regime is lower by ${rs(Math.abs(est.difference_old_minus_new_paise))}.`}</>}>
        <Table captionHidden caption="Old and new regime estimate" bare minWidth={420} getKey={(r) => r.label}
          columns={[
            { key: "label", header: "", rowHeader: true, render: (r: any) => r.label },
            { key: "n", header: "New regime", align: "right", render: (r: any) => rs(r.n) },
            { key: "o", header: "Old regime", align: "right", render: (r: any) => rs(r.o) },
          ]}
          rows={rows} total={{ label: "Estimated tax", n: rs(nw.total_tax_paise), o: rs(old.total_tax_paise) }} />
      </Card>
      <Card title="Suggestions">
        <ul className="an-list rp-tax-ideas">
          {(est.suggestions || []).map((s: any) => <li key={s.id}><strong>{s.title}</strong><span className="an-muted">{s.detail}</span></li>)}
        </ul>
      </Card>
      <Card title="What this estimate assumes">
        <details className="rp-report-context"><summary>Rules and limits ({est.rule_version})</summary>
          <ul className="an-list">{(est.assumptions || []).map((a: string, i: number) => <li key={i}>{a}</li>)}</ul>
        </details>
      </Card>
    </>
  );
}

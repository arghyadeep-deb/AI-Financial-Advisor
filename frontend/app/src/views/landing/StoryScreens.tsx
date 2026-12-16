import { Card } from "../../ui";
import { money, type LandingScenario } from "./storyScenario";

type Props = { scenario: LandingScenario };
const Label = () => <p className="lp-preview">Fictional example · Synthetic preview · not verified</p>;
export function FigureRow({ label, value, source }: { label: string; value: string; source: string }) {
  return <div className="lp-row"><span>{label}<small>{source}</small></span><strong>{money(value)}</strong></div>;
}
function Entries({ scenario: s }: Props) {
  return <div className="lp-entries">{s.entries.map(e => <div key={e.id}><span>{e.label}</span><strong>{money(e.amount)}</strong><small>{e.id} · source row {e.row} · {e.kind === "transfer" ? "Transfer · excluded from income and expenses" : e.kind === "debt" ? "Debt · separate from expenses" : e.kind === "income" ? "Income" : "Purchase"}</small></div>)}</div>;
}
export function StatementScreen({ scenario: s }: Props) {
  return <Card as="h2" title="Sample statement preview" className="lp-frame"><Label/><p className="lp-meta">SYNTH_A · 1–31 Jan 2026 · synthetic-inr-v1</p><FigureRow label="Opening balance" value={s.opening} source={s.sources.opening}/><Entries scenario={s}/><FigureRow label="Closing balance" value={s.closing} source={s.sources.closing}/><p className="lp-note">Before review · Awaiting sample review</p></Card>;
}
export function CheckedTransactionsScreen({ scenario: s }: Props) {
  return <Card as="h2" title="Checked sample entries" className="lp-frame"><Label/><Entries scenario={s}/><p className="lp-note">7 confirmed sample entries · Balance check matched</p><p className="lp-note">Opening + salary − purchases − debt − transfer = closing</p><p className="lp-note">{money(s.opening)} + {money(s.income)} − {money(s.expenses)} − {money(s.debt)} − {money(s.transfer)} = {money(s.closing)}</p><p className="lp-note">Household coverage not declared</p></Card>;
}
export function MonthlyReportScreen({ scenario: s }: Props) {
  return <Card as="h2" title="Sample monthly report" className="lp-frame"><Label/><p className="lp-meta">January 2026 · one fictional account</p><FigureRow label="Income" value={s.income} source={s.sources.income}/><FigureRow label="Categorised spending" value={s.expenses} source={s.sources.expenses}/><FigureRow label="Debt payment" value={s.debt} source={s.sources.debt}/><FigureRow label="Before reserves" value={s.beforeReserves} source={s.sources.beforeReserves}/><FigureRow label="Reserve top-up" value={s.reserve} source={s.sources.reserve}/><FigureRow label="Buffer" value={s.buffer} source={s.sources.buffer}/><div className="lp-result"><span>Estimated amount left · estimate<small>{s.sources.contribution}</small></span><strong>{money(s.contribution)}</strong></div><p className="lp-note">Own-account transfer: {money(s.transfer)} · {s.sources.transfer}. Excluded from income and expenses.</p><p className="lp-note">Selected account: 31/31 days checked · Household coverage not declared</p></Card>;
}
export function BudgetGoalScreen({ scenario: s }: Props) {
  return <Card as="h2" title="Sample plan" className="lp-frame"><Label/><p className="lp-meta">Draft example · nothing saved</p><h3>Emergency reserve · Profile estimate</h3><FigureRow label="Declared savings" value={s.savings} source={s.sources.savings}/><FigureRow label="Example target" value={s.target} source={s.sources.target}/><FigureRow label="Remaining gap" value={s.gap} source={s.sources.gap}/><FigureRow label="Monthly reserve top-up" value={s.reserve} source={s.sources.reserve}/><FigureRow label="Declared debt balance" value={s.debtBalance} source={s.sources.debtBalance}/><p className="lp-note">Monthly limit: Not supplied</p><p className="lp-note">Budget comparison: Unavailable</p><p className="lp-note">Goal date and funding account: Not supplied</p><p className="lp-note">Affordable proposed funding this month: {money(s.contribution)}</p><p className="lp-note">After the reserve top-up and buffer · {s.sources.contribution}. Estimate, not verified.</p></Card>;
}

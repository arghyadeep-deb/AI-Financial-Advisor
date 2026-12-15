// A fixed, clearly labelled sample. It makes NO requests and shows no stored data, so it can never mix with a real account.
// It reads the same fictional January as the home page and the sign-up page, so the example never changes between screens.
import { Banner, Card, LinkButton, Ledger, PageHeader, StatBlock, Table } from "../ui";
import { TargetRow } from "../charts";
import { LANDING_SCENARIO as sample, money } from "./landing/storyScenario";
import "./demo.css";

type Entry = typeof sample.entries[number];
const rupees = (paise: string) => Number(paise) / 100;
const months = rupees(sample.savings) / rupees(sample.expenses);

export function Demo() {
  return (
    <div className="dm">
      <PageHeader title="Sample report" subtitle="Invented numbers for a made-up person, to show what Advisor gives you." />
      <Banner kind="warn" lead="Sample data, not yours.">Nothing here is read from an account, and nothing you do here is saved. Create an account to see your own numbers.</Banner>

      <div className="dm-grid">
        <div className="dm-stack">
          <StatBlock strong size="hero" label="Left in this example" value={money(sample.contribution)} note="Fictional January, same as the home page" />
          <Card title="How the month works out">
            <Ledger caption="Fictional January sample month" rows={[
              { label: "Income", value: money(sample.income) },
              { op: "−", label: "Expenses", value: money(sample.expenses) },
              { op: "−", label: "Debt payment", value: money(sample.debt) },
              { op: "=", kind: "sub", label: "Left before reserves", value: money(sample.beforeReserves) },
              { op: "−", label: "Emergency savings top-up", value: money(sample.reserve) },
              { op: "−", label: "Extra cash buffer", value: money(sample.buffer) },
              { op: "=", kind: "total", label: "Left in this example", value: money(sample.contribution) },
            ]} />
            <p>The top-up is not a posted transfer. No investment allocation is shown.</p>
          </Card>
        </div>
        <Card title="Emergency savings">
          <TargetRow name="Emergency fund" valueText={months.toFixed(1) + " months"} value={Number(months.toFixed(1))} target={6} max={9} status="close" targetLabel="target 6 months" ariaLabel={"Emergency fund " + months.toFixed(1) + " months of expenses, target 6 months"} />
          <p>Declared savings: {money(sample.savings)}. Six-month target: {money(sample.target)}. Remaining gap: {money(sample.gap)}.</p>
        </Card>
      </div>

      <Card title="January entries (sample)" flush footer="A report only counts entries you confirmed, and it says so when some days are not covered.">
        <div className="dm-sum">
          <StatBlock size="md" label="Money in" value={money(sample.income)} />
          <StatBlock size="md" label="Money out" value={money(String(BigInt(sample.expenses) + BigInt(sample.debt)))} note="Spending and debt payment" />
          <StatBlock size="md" label="Own-account transfer" value={money(sample.transfer)} note="Excluded from spending" />
        </div>
        <Table<Entry>
          bare
          caption="Sample entries for January"
          captionHidden
          rows={[...sample.entries]}
          getKey={(r) => r.id}
          columns={[
            { key: "id", header: "Source", render: (r) => r.id + " · row " + r.row },
            { key: "label", header: "Description" },
            { key: "amount", header: "Amount", align: "right", render: (r) => money(r.amount) },
          ]}
        />
      </Card>

      <div className="dm-end">
        <LinkButton variant="primary" href="#/signup">Create your account</LinkButton>
        <LinkButton href="#/">Back</LinkButton>
        <p className="dm-note">Educational estimates, not licensed investment, tax or credit advice.</p>
      </div>
    </div>
  );
}

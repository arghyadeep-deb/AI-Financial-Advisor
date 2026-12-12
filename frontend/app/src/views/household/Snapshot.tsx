import { Banner, Card, Ledger } from "../../ui";
import { paiseText } from "./common";

type Obs = { reference: string; kind: string; valued_on: string; source: string; ownership_fraction: unknown; value_paise: unknown; allocated_paise: unknown; unallocated_paise: unknown; unallocated_share: unknown };

/** A net-worth snapshot: totals, then each observation with its date, source and share, so nothing is hidden behind a total. */
export function Snapshot({ title, data }: { title: string; data: any }) {
  const observations: Obs[] = data?.observations || [];
  const missing: string[] = data?.missing_inputs || [];
  return (
    <Card title={title}>
      <div className="hh-stack">
        <Banner kind="warn" lead="Unverified.">You typed these values and they are only partly complete. Dates and coverage may differ. They are not added to your bank or portfolio totals.</Banner>
        <Ledger caption="Assets, liabilities and net worth from the declared observations" rows={[
          { label: "Assets", value: paiseText(data?.assets_paise) },
          { label: "Liabilities", op: "−", value: paiseText(data?.liabilities_paise) },
          { label: "Net worth", op: "=", kind: "total", value: paiseText(data?.net_worth_paise) },
        ]} />
        {observations.length ? (
          <ul className="hh-obs">
            {observations.map((o, i) => (
              <li key={o.reference + i}>
                <p className="hh-obs-name"><strong>{o.reference}</strong> ({o.kind})</p>
                <p className="hh-obs-line">{`${o.valued_on} • source: ${o.source === "user_declared" ? "entered by you" : o.source} • ownership fraction: ${o.ownership_fraction}`}</p>
                <p className="hh-obs-line">{`observed whole value: ${paiseText(o.value_paise)} • owned value: ${paiseText(o.allocated_paise)} • unallocated value: ${paiseText(o.unallocated_paise)} • unallocated share: ${o.unallocated_share}`}</p>
              </li>
            ))}
          </ul>
        ) : <p className="hh-obs-line">Unavailable: no declared observations.</p>}
        {missing.length ? <p className="hh-obs-line">Missing inputs: {missing.map((m) => m.replace(/_/g, " ")).join(", ")}</p> : null}
        <p className="hh-obs-line">Planning allocation unavailable: shared inventory is not spendable planning capacity.</p>
      </div>
    </Card>
  );
}

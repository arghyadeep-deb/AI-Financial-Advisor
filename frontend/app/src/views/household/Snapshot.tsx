import { Banner, Card, Ledger } from "../../ui";
import { formatPaiseExact } from "../../format";
import { paiseText } from "./common";

const whole = (p: unknown) => formatPaiseExact(p, { decimals: "none" });
const isPaise = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v);

/** When no observations give a net worth, the figures typed on Profile still give a rough one. */
function ProfileEstimate({ profile }: { profile: any }) {
  const sav = profile?.existing_savings_paise, inv = profile?.existing_investments_paise, debt = profile?.existing_debts_paise;
  if (![sav, inv, debt].some(isPaise)) return null;
  const parts = [isPaise(sav) ? `savings ${whole(sav)}` : null, isPaise(inv) ? `investments ${whole(inv)}` : null].filter(Boolean).join(" + ");
  const total = (isPaise(sav) ? sav : 0) + (isPaise(inv) ? inv : 0) - (isPaise(debt) ? debt : 0);
  return (
    <p className="hh-obs-line">
      From your Profile instead: {parts || "nothing saved"}{isPaise(debt) ? ` − debts ${whole(debt)}` : ""} = about {whole(total)}.
      This is a rough figure from what you typed on Profile, and it isn't added to the totals above.
    </p>
  );
}

// Plain words for the missing-input codes the net-worth snapshot returns.
const MISSING_WORDS: Record<string, string> = {
  declared_observations: "your accounts and holdings",
  verified_account_inventory: "accounts checked against bank or broker records",
};

type Obs = { reference: string; kind: string; valued_on: string; source: string; ownership_fraction: unknown; value_paise: unknown; allocated_paise: unknown; unallocated_paise: unknown; unallocated_share: unknown };

/** A net-worth snapshot: totals, then each observation with its date, source and share, so nothing is hidden behind a total. */
export function Snapshot({ title, data, profile }: { title: string; data: any; profile?: any }) {
  const observations: Obs[] = data?.observations || [];
  const missing: string[] = data?.missing_inputs || [];
  return (
    <Card title={title}>
      <div className="hh-stack">
        <Banner kind="warn" lead="Unverified.">You typed these values and they are only partly complete. Dates and coverage may differ. They are not added to your bank or portfolio totals.</Banner>
        <Ledger caption="Assets, liabilities and net worth from the accounts and holdings you entered" rows={[
          { label: "Assets", value: paiseText(data?.assets_paise) },
          { label: "Liabilities", op: "−", value: paiseText(data?.liabilities_paise) },
          { label: "Net worth", op: "=", kind: "total", value: paiseText(data?.net_worth_paise) },
        ]} />
        {!isPaise(data?.net_worth_paise) && profile ? <ProfileEstimate profile={profile} /> : null}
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
        ) : <p className="hh-obs-line">Nothing to show yet: no accounts or holdings entered.</p>}
        {missing.length ? <p className="hh-obs-line">Not added yet: {missing.map((m) => MISSING_WORDS[m] ?? m.replace(/_/g, " ")).join(", ")}</p> : null}
        <p className="hh-obs-line">Shared items here are not counted as money you can spend or invest.</p>
      </div>
    </Card>
  );
}

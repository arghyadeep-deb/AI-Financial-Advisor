import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { api, loadProfile } from "../../lib";
import { Banner, Button, Card, EmptyState, Field, Icon, SkeletonRows, TextInput } from "../../ui";
import { ActionCard, type Def } from "./ActionCard";
import { ObservationEditor, type Book } from "./ObservationEditor";
import { Snapshot } from "./Snapshot";
import { adultLabel, failureBanner, isUnavailable, newKey } from "./common";

const enc = encodeURIComponent;
const asRevision = (v: string) => (v === "" ? null : Number(v));

const Disclosure = ({ summary, children }: { summary: string; children: ReactNode }) => (
  <details className="hh-disc"><summary><span>{summary}</span><Icon name="chevron" size={16} /></summary><div className="hh-disc-body">{children}</div></details>
);

/** Net worth from observations you declare, plus the household sharing tools. A preview: nothing here is verified. */
export function HouseholdBody() {
  const [phase, setPhase] = useState<"loading" | "disabled" | "missing" | "error" | "ready">("loading");
  const [book, setBook] = useState<Book | null>(null);
  const [problem, setProblem] = useState<ReactNode>(null);
  const [startBusy, setStartBusy] = useState(false);
  const [startNote, setStartNote] = useState<ReactNode>(null);
  const [warn, setWarn] = useState<ReactNode>(null);
  const [nonce, setNonce] = useState<Record<string, number>>({});
  const [profile, setProfile] = useState<any>(null);
  useEffect(() => {
    let live = true;
    void loadProfile().then((p: any) => { if (live) setProfile(p); }).catch(() => undefined);
    return () => { live = false; };
  }, []);
  const startKey = useRef(newKey());

  const loadBook = useCallback(async () => {
    // Capability first: disabled, empty and data are different states; creation is offered only when empty.
    const cap = await api("/capabilities/household");
    if (!cap.ok) {
      if (isUnavailable(cap)) setPhase("disabled"); else { setProblem(failureBanner(cap)); setPhase("error"); }
      return cap;
    }
    if (cap.data?.state === "disabled") { setPhase("disabled"); return cap; }
    if (cap.data?.state === "empty") { setPhase("missing"); return cap; }
    const r = await api("/networth");
    if (r.ok) { setBook(r.data); setPhase("ready"); return r; }
    if (isUnavailable(r)) setPhase("missing"); else { setProblem(failureBanner(r)); setPhase("error"); }
    return r;
  }, []);
  useEffect(() => { void loadBook(); }, [loadBook]);

  async function start() {
    setStartBusy(true); setStartNote(null);
    const r = await api("/networth", { method: "POST", body: { expected_revision: 0, reason: "Explicitly initialized synthetic inventory", idempotency_key: startKey.current, data: { observations: [], coverage: "partial" } } });
    setStartBusy(false);
    if (r.ok) { await loadBook(); return; }
    setStartNote(isUnavailable(r) ? <Banner kind="info">Household is not available yet.</Banner> : failureBanner(r));
  }

  async function saved(ordinal: number | null) {
    const r = await api("/networth");
    if (!r.ok) { setWarn(<><Banner kind="warn">Saved, but the latest list could not be loaded. Reload to review it.</Banner>{failureBanner(r)}</>); return; }
    setWarn(null);
    setBook(r.data);
    setNonce((n) => (ordinal === null ? { ...n, add: (n.add || 0) + 1 } : { ...n, ["o" + ordinal]: (n["o" + ordinal] || 0) + 1 }));
  }

  // Household tools: IDs and revisions flow from one form to the next.
  const [houseId, setHouseId] = useState("");
  const [houseRevision, setHouseRevision] = useState("");
  const [grantRevision, setGrantRevision] = useState("0");
  const [results, setResults] = useState<ReactNode>(null);
  const [shared, setShared] = useState<ReactNode>(null);
  const [refreshing, setRefreshing] = useState(false);

  if (phase === "loading") return <div aria-busy="true"><SkeletonRows rows={4} /></div>;
  if (phase === "error") return <>{problem}</>;
  if (phase === "disabled") {
    return (
      <EmptyState illustration="apartment" title="Household is not available in this build">
        <p>Household sharing and net worth are switched off here, so nothing can be created or shared. Your other pages are unaffected.</p>
      </EmptyState>
    );
  }
  if (phase === "missing" || !book) {
    return (
      <>
        <EmptyState illustration="apartment" title="No accounts or holdings added yet"
          actions={<Button variant="primary" loading={startBusy} loadingLabel="Starting…" onClick={() => void start()}>Start a test list</Button>}>
          <p>You have not added any accounts or holdings on this account yet.</p>
          <p>A test list is a preview. You type in assets and liabilities by hand, and nothing is checked against a real account.</p>
        </EmptyState>
        {startNote ? <div className="hh-after">{startNote}</div> : null}
      </>
    );
  }

  const adult: Def = { key: "adult_confirmed", label: adultLabel, type: "checkbox" };
  const observations = book.data.observations;

  return (
    <div className="hh-page">
      {warn}
      <div className="hh-stack">
        <Snapshot title="Personal net worth — your observations only" data={book.snapshot} profile={profile} />
        <p className="hh-rev">{book.revision === 1 ? "Saved once" : "Saved " + book.revision + " times"}</p>
        <div className="hh-list">
          {observations.map((o, i) => (
            <Disclosure key={`${i}-${nonce["o" + i] || 0}`} summary={"Edit " + o.reference}>
              <ObservationEditor book={book} item={o} ordinal={i} onSaved={saved} />
            </Disclosure>
          ))}
          <Disclosure summary="Add asset or liability">
            <ObservationEditor key={nonce.add || 0} book={book} onSaved={saved} />
          </Disclosure>
        </div>
      </div>

      <div className="hh-tools">
        <Card title="Open a household">
          <div className="hh-form">
            <p>To join a household, ask its owner for the household ID and type it below. Load the shared view first so the version number is current. A file you download stays on your device and can't be taken back later.</p>
            <Field label="Household ID" id="household-id"><TextInput value={houseId} onChange={(e) => setHouseId(e.target.value)} /></Field>
            <Field label="Household version number" hint="Shown when you load the household." id="household-revision"><TextInput type="number" step={1} min={0} value={houseRevision} onChange={(e) => setHouseRevision(e.target.value)} /></Field>
            <Field label="Sharing version number (0 if you haven't shared yet)" id="grant-revision"><TextInput type="number" step={1} min={0} value={grantRevision} onChange={(e) => setGrantRevision(e.target.value)} /></Field>
          </div>
        </Card>

        <ActionCard title="Create household" defs={[{ key: "label", label: "Household label" }, adult]}
          onSubmit={(values) => api("/households", { method: "POST", body: values })}
          onSuccess={(data) => {
            setHouseId(String(data.id)); setHouseRevision(String(data.revision));
            setResults(<Banner kind="info">{`Created ${data.label}. Household ID: ${data.id}. You declared you are 18 or older on ${String(data.adult_declared_at).slice(0, 10)}; Advisor does not check this.`}</Banner>);
          }} />

        <ActionCard title="Create invitation" defs={[{ key: "member_id", label: "Their Advisor user number", type: "number" }, adult]}
          onSubmit={(values) => api("/households/" + enc(houseId) + "/invites", { method: "POST", body: { ...values, expected_revision: asRevision(houseRevision) } })}
          onSuccess={(data) => {
            setHouseRevision(String(data.household_revision));
            setResults(<><Banner kind="info">{`Invitation ID: ${data.id} • expires: ${data.expires_at}`}</Banner><p className="hh-token">{"Invitation token (share privately with the invitee): " + data.token}</p></>);
          }} />

        <ActionCard title="Accept invitation" defs={[{ key: "identity", label: "Invitation ID" }, { key: "token", label: "Invitation token", type: "password" }, adult]}
          onSubmit={({ identity, ...values }) => api("/household-invites/" + enc(identity) + "/accept", { method: "POST", body: values })}
          onSuccess={(data, ctl) => {
            setHouseId(String(data.household_id));
            setResults(<Banner kind="info">You joined the household. Advisor does not check your age declaration. Nothing is shared until someone chooses to share an account.</Banner>);
            ctl.set("token", "");
          }} />

        <ActionCard title="Save account permissions"
          defs={[
            { key: "member_id", label: "Recipient user ID", type: "number" },
            { key: "view", label: "What to share", type: ["networth", "protection"], names: { networth: "Net worth", protection: "Insurance policies" } },
            { key: "resource", label: "Account or holding name to share" },
            ...["summaries", "transactions", "documents", "exports"].map((p): Def => ({ key: p, label: "Allow " + p, type: "checkbox" })),
            { key: "granted", label: "Share this (untick to stop sharing)", type: "checkbox", initial: true },
          ]}
          onSubmit={(values) => {
            const { member_id, view, resource, granted } = values;
            return api("/households/" + enc(houseId) + "/grants", { method: "PUT", body: { member_id, view, resource, granted, permissions: ["summaries", "transactions", "documents", "exports"].filter((p) => values[p]), expected_revision: asRevision(grantRevision) } });
          }}
          onSuccess={(data) => {
            setGrantRevision(String(data.revision));
            setResults(<Banner kind="info">{`Account ${data.resource} • grant revision ${data.revision} • enabled: ${data.granted} • permissions: ${data.permissions.join(", ")}`}</Banner>);
          }} />
      </div>

      <div className="hh-stack" aria-live="polite">{results}</div>
      <div className="hh-stack">
        <div>
          <Button loading={refreshing} loadingLabel="Refreshing…" onClick={async () => {
            setRefreshing(true); setShared(null);
            const r = await api("/households/" + enc(houseId) + "/snapshot");
            setRefreshing(false);
            if (r.ok) { setHouseRevision(String(r.data.household_revision)); setShared(<Snapshot title="Household consolidated — personal plus explicitly shared observations" data={r.data} />); }
            else setShared(failureBanner(r));
          }}>Refresh shared snapshot</Button>
        </div>
        {shared}
      </div>
    </div>
  );
}

import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, loadLast, contributionState, runAnalysis } from "../lib";
import { Banner, Button, Card, EmptyState, Field, PageHeader, Select, StatBlock, TextInput } from "../ui";
import { QuotaMeter } from "../charts";
import { formatDate, formatINR, formatPaiseExact } from "../format";
import {
  CashLedger, Disclaimer, HORIZON_LABEL, InvestmentResults, LoadingBody, ProfileMissing, RISK_LABEL, RunBanners, partlyLine, safeAmount, useSaved,
} from "./analysisShared";
import { newKey } from "./money/common";
import { useCapability, useTaxEstimate } from "./taxSaving";
import "./portfolio.css";

const RISKS = Object.entries(RISK_LABEL).map(([value, label]) => ({ value, label }));
const HORIZONS = Object.entries(HORIZON_LABEL).map(([value, label]) => ({ value, label }));

export function Portfolio() {
  const { data, refresh } = useSaved();
  const [risk, setRisk] = useState<string | null>(null);
  const [horizon, setHorizon] = useState<string | null>(null);
  const [shown, setShown] = useState<any>(null);
  const [busy, setBusy] = useState<"saved" | "whatif" | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const taxOn = useCapability("/capabilities/tax-suggestions");
  const taxEstimate = useTaxEstimate(taxOn);

  useEffect(() => {
    if (data?.profile && risk === null) { setRisk(data.profile.risk_tolerance ?? "moderate"); setHorizon(data.profile.investment_horizon ?? "long"); }
  }, [data, risk]);

  if (!data) return <><PageHeader title="Portfolio planner" /><LoadingBody /></>;
  const { profile, last } = data;
  const sub = "How much you can invest each month, and a rules-based split.";
  if (!profile) {
    return (
      <>
        <PageHeader title="Portfolio planner" subtitle={sub} />
        <div className="an-stack"><ProfileMissing /><ObservedHoldings /><CurrentValues /></div>
      </>
    );
  }

  const savedInv = last.results?.investment || null;
  const savedResp = last.found && savedInv ? { results: last.results, status: last.status, stale: last.stale, section_status: last.section_status, snapshot: last.snapshot, is_scenario: false } : null;
  const resp = shown ?? savedResp;
  const inv = resp?.results?.investment || null;
  const scenario = !!resp?.is_scenario;
  const snap = resp ? (resp.snapshot ?? {}) : (last.snapshot ?? {});
  const none = !!inv && contributionState(snap) !== "available";
  const safe = safeAmount(snap, inv);

  // The projection: the simulation result when this response has one, otherwise the plan line from the investment result alone.
  let sim = resp?.results?.simulation || null;
  if (!sim && inv && inv.projected_corpus_10yr != null) {
    sim = { optimized_trajectory: { corpus_5yr: inv.projected_corpus_5yr, corpus_10yr: inv.projected_corpus_10yr, corpus_20yr: inv.projected_corpus_20yr }, projection_label: inv.projection_label };
  }

  async function runSaved() {
    setBusy("saved"); setErr(null);
    const r = await runAnalysis("investment");
    setBusy(null);
    if (!r.ok) { setErr(r.error); return; }
    setShown(r.data);
    await loadLast(true);
    await refresh();
  }
  async function runWhatIf() {
    setBusy("whatif"); setErr(null);
    const r = await runAnalysis("investment", { risk_tolerance: risk, investment_horizon: horizon });
    setBusy(null);
    if (!r.ok) { setErr(r.error); return; }
    setShown(r.data);
  }

  const action = <Button variant={inv ? "secondary" : "primary"} loading={busy === "saved"} loadingLabel="Working…" disabled={busy !== null} onClick={runSaved}>Plan on saved profile</Button>;

  const hero = inv && !none ? (
    <section className="ui-card pf-hero" aria-label="Monthly amount you can invest">
      <div className="ui-card-body pf-hero-body">
        <div className="pf-hero-fig">
          <div className="pf-hero-label">{scenario ? "What-if, not saved: estimated amount left with these preferences" : "Estimated amount left, from your saved profile"}</div>
          <p className="pf-hero-num"><span className="pf-hero-big">{safe !== null ? formatINR(safe) : "—"}</span><span className="pf-hero-unit">a month</span></p>
          <p className="pf-hero-note">An estimate from your declared numbers. Fixed rules set it. It is never above what is left after bills.</p>
        </div>
        <div className="pf-hero-side">
          <CashLedger snap={snap} />
          {safe !== null && typeof snap.flow_capacity_paise === "number" && snap.flow_capacity_paise > 0 ? (
            <QuotaMeter value={safe} total={snap.flow_capacity_paise / 100}
              summary={<><strong>Invest {formatINR(safe)}</strong> <span className="ch-quota-of">of {formatINR(snap.flow_capacity_paise / 100)} left after bills</span></>}
              left={formatINR(0)} right={`${formatINR(snap.flow_capacity_paise / 100 - safe)} stays as buffer`} />
          ) : null}
        </div>
      </div>
    </section>
  ) : null;

  return (
    <>
      <PageHeader title="Portfolio planner" subtitle={sub} action={action} status={resp ? partlyLine(resp) : undefined} />
      <div className="an-stack">
        <section className="ui-card pf-prefs" role="group" aria-label="Preferences">
          <div className="ui-card-body pf-prefs-body">
            <Field label="Risk comfort" id="pf_risk"><Select value={risk ?? ""} onChange={(e) => setRisk(e.target.value)} options={RISKS} /></Field>
            <Field label="Time horizon" id="pf_hor"><Select value={horizon ?? ""} onChange={(e) => setHorizon(e.target.value)} options={HORIZONS} /></Field>
            <div className="pf-prefs-go"><Button loading={busy === "whatif"} loadingLabel="Working…" disabled={busy !== null} onClick={runWhatIf}>Try these preferences</Button></div>
          </div>
          <p className="pf-prefs-note">Trying preferences is a what-if. It never changes your saved profile.</p>
        </section>

        <div aria-live="polite">{err ? <Banner kind="bad">{err}</Banner> : null}</div>
        {resp ? <RunBanners resp={resp} /> : null}

        {!inv ? (
          <EmptyState title="No saved plan yet" illustration="ledger">
            <p>{resp ? "No result was returned." : "Run it on your saved profile with the button at the top, or try preferences above."}</p>
          </EmptyState>
        ) : (
          <InvestmentResults inv={inv} snap={snap} sim={sim} start={Number(profile.existing_investments) || 0} headline={hero} taxEstimate={taxEstimate} />
        )}

        <ObservedHoldings declared={Number(profile.existing_investments) || 0} />
        <CurrentValues />
        <Disclaimer />
      </div>
    </>
  );
}

/* ---------- observed holdings: declared observations, separate from projections ---------- */

const pz = (p: unknown) => formatPaiseExact(p);

// Saving a holding from the forms below tells both holdings cards to read the list again.
const HOLDINGS_EVENT = "advisor:holdings-changed";
const holdingsChanged = () => window.dispatchEvent(new Event(HOLDINGS_EVENT));
/** The Current values card shares what it loaded, so the holdings card above shows the same prices. */
const CURRENT_VALUES_EVENT = "advisor:current-values";
function shareCurrentValues(data: any) {
  window.dispatchEvent(new CustomEvent(CURRENT_VALUES_EVENT, { detail: data }));
}

function useHoldingsTick(): number {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const on = () => setTick((t) => t + 1);
    window.addEventListener(HOLDINGS_EVENT, on);
    return () => window.removeEventListener(HOLDINGS_EVENT, on);
  }, []);
  return tick;
}

const STATUS_SENTENCE: Record<string, string> = {
  complete: "Complete: every holding has a dated price, so a total is shown.",
  partial: "Partial: some holdings have no usable price or date, or the list is out of date, so no total is shown. Figures below cover priced holdings only.",
  unavailable: "Not available: no holding has a dated price yet, so no value is shown.",
};
const MISSING_WORD: Record<string, string> = { price: "price", price_paise: "price", price_date: "price date", price_source: "price source", price_version: "price version", price_expires: "price expiry date", price_expiry: "price expiry date", currency: "currency", currency_mismatch: "currency does not match", future_price: "price dated in the future", expired_price: "price has expired" };
const missingWords = (codes: unknown): string => (Array.isArray(codes) ? codes : []).map((c) => MISSING_WORD[String(c)] ?? String(c).replace(/_/g, " ")).join(", ");

export function ObservedHoldings({ declared = 0 }: { declared?: number } = {}) {
  const [v, setV] = useState<any>(null);
  const [fail, setFail] = useState<{ status: number; error: string | null } | null>(null);
  const [ready, setReady] = useState(false);
  // Pilot preview: the same server prices as the Current values card (AMFI NAV for funds, else the
  // owner's dated price), so both cards show one value per holding. Off or failing: strict valuation only.
  const [cv, setCv] = useState<any>(null);
  const changed = useHoldingsTick();

  useEffect(() => {
    let live = true;
    void api("/portfolio/valuation?details=true").then((r) => {
      if (!live) return;
      if (r.ok) { setV(r.data); setFail(null); } else setFail({ status: r.status, error: r.error });
      setReady(true);
    });
    // Ask first whether the pilot preview is on, so a switched-off build makes no failing request.
    void (async () => {
      const cap = await api("/capabilities/current-values");
      if (!live) return;
      if (!cap.ok || cap.data?.state !== "enabled") { setCv(null); return; }
      const r = await api("/portfolio/current-values");
      if (live) setCv(r.ok && r.data && r.data.holdings_revision !== undefined ? r.data : null);
    })();
    return () => { live = false; };
  }, [changed]);

  // After an add or remove the two cards load in parallel; take the Current values card's copy as well,
  // so a slow or failed first read here never leaves this card showing "missing price".
  useEffect(() => {
    const on = (e: Event) => {
      const d = (e as CustomEvent).detail;
      if (d && d.holdings_revision !== undefined) setCv(d);
    };
    window.addEventListener(CURRENT_VALUES_EVENT, on);
    return () => window.removeEventListener(CURRENT_VALUES_EVENT, on);
  }, []);

  let body: ReactNode;
  if (!ready) body = <div aria-busy="true" className="pf-obs-wait">Loading holdings…</div>;
  else if (fail?.status === 404 && fail.error === "Portfolio resource not found.") {
    body = <div className="pf-obs-empty"><p><strong>No holdings recorded yet.</strong></p>{declared > 0 ? <p>Your profile says you have {formatINR(declared)} invested in total, and the health score counts it. Add each fund or stock below to see what it is worth today.</p> : null}<p>Total value: unknown. Add holdings to see a valuation.</p></div>;
  } else if (fail) {
    body = [404, 503].includes(fail.status)
      ? <Banner kind="info">This feature is not available yet, or the resource is missing or not shared with you.</Banner>
      : <Banner kind="bad">{fail.status === 409 ? "Conflict: your input is preserved. Reload this screen to review the latest revision before retrying. " + (fail.error ?? "") : fail.error ?? "Request failed."}</Banner>;
  } else if (v) {
    const none = !(v.total_positions > 0) && !(v.observations || []).length;
    let openIndex = 0;
    const STATUS_WORD: Record<string, string> = { complete: "Complete", partial: "Partly priced", unavailable: "Not available" };
    const known = typeof v.known_subtotal_paise === "number" ? v.known_subtotal_paise : null;
    // Use the Current values prices only when they describe this same list of holdings.
    const shared = cv && cv.priced_holdings > 0 && cv.holdings_revision === v.holdings_revision ? cv : null;
    const cvRow = (x: any) => (shared?.holdings || []).find((r: any) => r.instrument_id === x.instrument_id && r.account_ref === x.account_ref && typeof r.value_paise === "number");
    const status = shared ? shared.status : v.status;
    const classes = Object.entries(v.asset_class_paise || {}) as [string, number][];
    body = none ? (
      <div className="pf-obs-empty">
        <p><strong>No holdings recorded yet.</strong></p>
        {declared > 0 ? <p>Your profile says you have {formatINR(declared)} invested in total, and the health score counts it. Add each fund or stock below to see what it is worth today.</p> : null}
        <p>Valuation status: {v.status}. Total value: unknown. We show a value only for holdings you have declared with a price and a date, and we never turn a missing number into zero.</p>
      </div>
    ) : (
      <>
        <div className="pf-sum">
          {shared ? (
            <>
              <StatBlock size="md" label="Total value" value={typeof shared.total_value_paise === "number" ? rupees(shared.total_value_paise, "Unknown") : "Unknown"} note={STATUS_WORD[shared.status] ?? String(shared.status)} />
              <StatBlock size="md" label="Priced so far" value={rupees(shared.known_value_paise, "Unknown")} note={`${shared.priced_holdings} of ${shared.total_holdings} holdings priced`} />
            </>
          ) : (
            <>
              <StatBlock size="md" label="Total value" value={typeof v.total_value_paise === "number" ? pz(v.total_value_paise) : "Unknown"} note={STATUS_WORD[v.status] ?? String(v.status)} />
              <StatBlock size="md" label="Priced so far" value={pz(v.known_subtotal_paise)} note={`${v.priced_positions} of ${v.total_positions} holdings priced`} />
            </>
          )}
          <StatBlock size="md" label="As of" value={formatDate(v.as_of)} note={v.stale ? "Out of date" : "Dated valuation"} />
        </div>
        <p className="pf-obs-status">{STATUS_SENTENCE[status] ?? "Status not available."}{shared ? " Values use the same prices as Current values below: AMFI's NAV for funds, otherwise the dated price you entered." : ""}</p>
        {(v.position_valuations || []).some((x: any) => x.missing_inputs?.length && !cvRow(x)) ? (
          <div className="pf-obs-missing">
            <h3 className="pf-h3">Holdings missing information</h3>
            <ul className="an-list">
              {(v.position_valuations || []).filter((x: any) => x.missing_inputs?.length && !cvRow(x)).map((x: any, i: number) => (
                <li key={i}>{x.instrument_id} • {x.account_ref}: no value shown, missing {missingWords(x.missing_inputs)}.</li>
              ))}
            </ul>
          </div>
        ) : null}
        <p className="pf-obs-returns">{typeof v.performance_status === "string" && !v.performance_status.startsWith("unavailable") ? "Returns: " + v.performance_status : "Returns: not available. A return needs dated cash flows and valuations for each holding, and we do not have them, so we show none and make no comparison with an index."}</p>
        <p className="pf-obs-note">These are the holdings you declared, shown as observed. A what-if on this page is a separate, unsaved calculation and never changes them. Nothing here is advice to buy or sell.</p>
        {v.superseded ? <Banner kind="warn" lead="A newer list of holdings exists.">This valuation is for an older revision. Reload to see the latest one.</Banner> : null}
        {status !== "complete" ? <p className="pf-obs-rule">A total appears only when every holding has a dated price. A missing price is never counted as zero.</p> : null}
        {classes.length && known ? (
          <div className="pf-alloc" role="group" aria-label="Priced value by asset class">
            <h3 className="pf-h3">By asset class</h3>
            <ul className="pf-alloc-list">
              {classes.map(([name, amount]) => (
                <li key={name}>
                  <div className="pf-alloc-row"><span>{name.replace(/_/g, " ")}</span><strong>{pz(amount)}</strong></div>
                  <svg className="pf-alloc-bar" aria-hidden="true" focusable="false" width="100%" height="6"><rect width="100%" height="6" rx="3" className="pf-alloc-track" /><rect width={Math.max(2, Math.min(100, (Number(amount) / known) * 100)) + "%"} height="6" rx="3" className="pf-alloc-fill" /></svg>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <h3 className="pf-h3">Holdings</h3>
        <div className="pf-obs-list">
          {(v.observations || []).map((p: any, i: number) => {
            // Engine observation ids enumerate open positions only. Never recompute finance in the browser.
            const missing = !p.closed && (v.missing_price_observations || []).includes(String(openIndex));
            if (!p.closed) openIndex++;
            const pv = (v.position_valuations || []).find((x: any) => x.instrument_id === p.instrument_id && x.account_ref === p.account_ref);
            const cr = p.closed ? null : cvRow(p);
            return (
              <details key={i} className="pf-obs-item">
                <summary>{p.instrument_id} • {p.account_ref}</summary>
                <div className="pf-obs-detail">
                  <p>Holding: {p.units} {Number(p.units) === 1 ? "unit" : "units"} • {p.currency ?? "currency unknown"} • observed {formatDate(p.observation_date)} • {p.closed ? "position closed" : "still held"}</p>
                  <p>Quote status: {p.closed ? "closed" : cr ? cr.label : missing ? "unavailable" : "available at valuation date"} • portfolio valuation status: {status}</p>
                  {cr && cr.basis === "amfi_nav" ? <p>Unit price: NAV ₹{cr.nav} • price date: {formatDate(cr.price_date)} • source: AMFI{cr.scheme_name ? ` (${cr.scheme_name})` : ""}</p>
                    : <p>Unit price: {pz(p.price_paise)} • price date: {p.price_date ? formatDate(p.price_date) : "unknown"} • source: {p.price_source ?? "unknown"} • version: {p.price_version ?? "unknown"} • expires: {p.price_expires ? formatDate(p.price_expires) : "unknown"}</p>}
                  {cr ? <p>This holding's value: {rupees(cr.value_paise)} • {cr.label}</p>
                    : pv ? <p>This holding's value: {pv.value_paise === null || pv.value_paise === undefined ? "unknown" : pz(pv.value_paise)}{pv.missing_inputs?.length ? " • missing: " + pv.missing_inputs.join(", ").replace(/_/g, " ") : ""}</p> : null}
                  <p>Cost basis: {pz(p.cost_basis_paise)} • issuer: {p.issuer_id ?? "unknown"} • asset class: {p.asset_class ?? "unknown"}</p>
                </div>
              </details>
            );
          })}
        </div>
        <details className="pf-tech">
          <summary>Valuation details and sources</summary>
          <div className="pf-obs">
            {shared ? <p>The figures in this section come from the strict valuation, which counts only prices you entered with a date, source and expiry. The values above use AMFI's NAV for funds, so the two can differ.</p> : null}
            <p>Valuation status: {v.status}{v.status === "complete" && !v.stale ? " (current dated valuation)" : ""} • as of: {formatDate(v.as_of)} • observation date: {formatDate(v.observation_date)} • holdings revision {v.holdings_revision}</p>
            <p>Total value: {pz(v.total_value_paise)} • dated total: {pz(v.dated_total_value_paise)} • known subtotal (priced subset): {pz(v.known_subtotal_paise)}</p>
            <p>Currency: {v.currency ?? "unknown"} • verification: {v.verification} • stale: {String(v.stale)}</p>
            <p>Coverage: {(v.coverage || []).join(", ")} • priced positions: {v.priced_positions}/{v.total_positions}</p>
            <p>Concentration scope: {v.concentration_scope}. No low-risk claim. {v.concentration_method}</p>
            <p>Issuer HHI: {v.issuer_hhi ?? "unknown"} • largest issuer share: {v.largest_issuer_share ?? "unknown"}</p>
            <p>Unclassified value: {pz(v.unknown_class_paise)} • unknown issuer value: {pz(v.unknown_issuer_paise)}</p>
            {[["Asset class", v.asset_class_paise], ["Issuer", v.issuer_paise]].flatMap(([label, amounts]: any) =>
              Object.entries(amounts || {}).map(([name, amount]) => <p key={label + name}>{label} {name}: {pz(amount)}</p>))}
          </div>
        </details>
      </>
    );
  }

  return (
    <Card title="Observed holdings">
      <p className="an-card-sub">What you have declared you hold, kept separate from projections. Named stock or fund picks are not offered.</p>
      {body}
    </Card>
  );
}

/* ---------- current values (pilot preview): AMFI NAV for funds, else the owner's dated price ---------- */

const NO_PRICE = "No current price yet";
// Whole rupees in Indian grouping, no paise. A missing figure is never shown as ₹0.
const rupees = (p: unknown, missing = NO_PRICE) => formatPaiseExact(p, { decimals: "none", missing });
const signedRupees = (p: unknown) => (typeof p === "number" && p > 0 ? "+" : "") + rupees(p, "—");
const pct = (bps: unknown) => {
  if (typeof bps !== "number" || !Number.isFinite(bps)) return "—";
  return (bps > 0 ? "+" : bps < 0 ? "−" : "") + (Math.abs(bps) / 100).toFixed(2) + "%";
};
const gainText = (paise: unknown, bps: unknown) => (typeof paise === "number" ? `${signedRupees(paise)} (${pct(bps)})` : "—");
const gainClass = (paise: unknown) => (typeof paise === "number" ? (paise > 0 ? " pf-cv-up" : paise < 0 ? " pf-cv-down" : "") : "");

function sourceLine(src: any): string {
  const read = src?.fetched_at ? formatDate(src.fetched_at) : null;
  switch (src?.state) {
    case "ok": return `Fund values use the latest NAV in AMFI's public daily NAV file${read ? ", read " + read : ""}.`;
    case "stale": return `AMFI's NAV file could not be refreshed just now, so funds use the last copy we read${read ? " on " + read : ""}.`;
    case "unavailable": return "AMFI's NAV file could not be reached, so funds use the dated price you entered, where you gave one.";
    default: return "Fund NAVs from AMFI are switched off, so values use the dated price you entered.";
  }
}

function FundCodeForm({ row, revision, onSaved }: { row: any; revision: number; onSaved: () => void }) {
  const [code, setCode] = useState<string>(row.fund_code ?? "");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const key = useRef({ sig: "", key: newKey() });
  const id = "pf_cv_" + String(row.account_ref + "_" + row.instrument_id).replace(/[^A-Za-z0-9_-]/g, "_");
  async function save() {
    setBusy(true); setMsg(null);
    const sig = code.trim() + "@" + revision;
    if (key.current.sig !== sig) key.current = { sig, key: newKey() };
    const r = await api("/portfolio/holdings/fund-code", { method: "POST", body: {
      expected_revision: revision, idempotency_key: key.current.key, reason: "Owner set AMFI fund code",
      account_ref: row.account_ref, instrument_id: row.instrument_id, fund_code: code.trim() || null } });
    setBusy(false);
    if (r.ok) { onSaved(); return; }
    setMsg(r.status === 409 ? "Your holdings changed since this page loaded. Reload and try again." : r.error ?? "Could not save the fund code.");
  }
  return (
    <div className="pf-cv-code">
      <Field label="AMFI scheme code or ISIN (optional)" id={id}>
        <TextInput value={code} maxLength={20} autoComplete="off" spellCheck={false} onChange={(e) => setCode(e.target.value)} />
      </Field>
      <Button variant="secondary" size="sm" loading={busy} loadingLabel="Saving…" disabled={busy} onClick={save}>{code.trim() ? "Save fund code" : "Clear fund code"}</Button>
      {msg ? <p className="pf-cv-err" role="alert">{msg}</p> : null}
      <p className="pf-cv-hint">Saving keeps every other detail and adds a new revision of your holdings. You can find the code on your account statement or AMFI's site.</p>
    </div>
  );
}

function CurrentValues() {
  const [v, setV] = useState<any>(null);
  const [state, setState] = useState<"loading" | "hidden" | "error" | "ready">("loading");
  const [canEdit, setCanEdit] = useState(false);  // adding/removing a holding is an owner-only preview
  const [tick, setTick] = useState(0);
  const changed = useHoldingsTick();

  useEffect(() => {
    let live = true;
    void (async () => {
      // Ask first whether the pilot preview is on, so a switched-off build makes no failing request.
      const cap = await api("/capabilities/current-values");
      if (!live) return;
      if (!cap.ok || cap.data?.state !== "enabled") { setState("hidden"); return; }
      setCanEdit(cap.data?.holdings_edit !== false);
      const r = await api("/portfolio/current-values");
      if (!live) return;
      // 404: the pilot preview went off in between. Show nothing, so the page is exactly as before.
      if (r.ok) { setV(r.data); setState("ready"); shareCurrentValues(r.data); } else setState(r.status === 404 ? "hidden" : "error");
    })();
    return () => { live = false; };
  }, [tick, changed]);

  if (state === "hidden" || state === "loading") return null;
  if (state === "error") {
    return <Card title="Current values"><Banner kind="info">Current values could not be loaded just now. The holdings above are unchanged.</Banner></Card>;
  }
  const rows: any[] = v?.holdings || [];
  const revision = typeof v?.holdings_revision === "number" ? v.holdings_revision : 0;
  if (v?.status === "no_holdings" || !rows.length) {
    return canEdit ? <Card title="Add a holding"><AddHoldingForm revision={revision} /></Card> : null;
  }
  const complete = typeof v.total_value_paise === "number";
  return (
    <Card title="Current values">
      <p className="an-card-sub">What each declared holding is worth at the latest price we have: AMFI's published NAV for mutual funds, otherwise the dated price you entered.</p>
      <div className="pf-sum">
        <StatBlock size="md" label={complete ? "Current value" : "Current value of priced holdings"}
          value={complete ? rupees(v.total_value_paise) : rupees(v.known_value_paise)}
          note={`${v.priced_holdings} of ${v.total_holdings} holdings priced`} />
        <StatBlock size="md" label="Gain or loss on holdings with a recorded cost" value={gainText(v.gain_paise, v.gain_bps)}
          note={typeof v.gain_cost_paise === "number" ? `On ${rupees(v.gain_cost_paise)} invested, ${v.gain_holdings} of ${v.total_holdings} holdings with a cost` : "Needs a cost for at least one priced holding"} />
        <StatBlock size="md" label="As of" value={formatDate(v.as_of)} note="Each holding shows its own price date" />
      </div>
      {!complete ? <p className="pf-obs-rule">A total appears only when every holding has a current price. A missing price is never counted as zero.</p> : null}
      <div className="table-scroll ui-tablebox" tabIndex={0} role="region" aria-label="Current value of each holding">
        <table className="ui-table pf-cv-table">
          <caption className="sr-only">Current value, price source and gain or loss of each holding</caption>
          <thead><tr>
            <th scope="col">Holding</th><th scope="col" className="ui-right">Units</th><th scope="col" className="ui-right">Current value</th>
            <th scope="col">Price source</th><th scope="col" className="ui-right">Gain or loss</th>
          </tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.account_ref + "|" + r.instrument_id}>
                <th scope="row">
                  <span className="pf-cv-name">{r.instrument_id}</span>
                  <span className="pf-cv-sub">{r.account_ref}{r.scheme_name && r.scheme_name !== r.instrument_id ? " • " + r.scheme_name : ""}</span>
                </th>
                <td className="ui-right">{r.units}</td>
                <td className={"ui-right" + (r.value_paise == null ? " pf-cv-missing" : "")}>{rupees(r.value_paise)}</td>
                <td>
                  <span className={r.stale ? "pf-cv-stale" : undefined}>{r.label}</span>
                  {r.basis === "amfi_nav" ? <span className="pf-cv-sub">NAV ₹{r.nav} • scheme {r.scheme_code}</span> : null}
                  {r.fund_code_not_found ? <span className="pf-cv-sub">No NAV in AMFI's file for fund code {r.fund_code}.</span> : null}
                  <details className="pf-cv-more">
                    <summary>{r.fund_code ? "Change fund code" : "Match to an AMFI fund"}</summary>
                    <FundCodeForm row={r} revision={v.holdings_revision} onSaved={holdingsChanged} />
                  </details>
                  {canEdit ? <RemoveHolding row={r} revision={v.holdings_revision} /> : null}
                </td>
                <td className={"ui-right" + gainClass(r.gain_paise)}>{gainText(r.gain_paise, r.gain_bps)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="pf-obs-note">{sourceLine(v.nav_source)} Funds are matched by ISIN, then AMFI scheme code, then exact scheme name.</p>
      <p className="pf-obs-note">Stock prices: we have no free live source we may use, so stocks show the dated price you entered.</p>
      <p className="pf-obs-note">{v.notice}</p>
      {canEdit ? <details className="pf-add">
        <summary>Add a holding</summary>
        <AddHoldingForm revision={revision} />
      </details> : null}
    </Card>
  );
}

/* ---------- add or remove one holding (pilot preview) ---------- */

const ASSET_OPTIONS = [
  { value: "", label: "Not sure" },
  { value: "equity", label: "Equity (stocks, equity funds)" },
  { value: "debt", label: "Debt (bonds, debt funds, FDs)" },
  { value: "gold", label: "Gold" },
  { value: "cash", label: "Cash (liquid funds, savings)" },
];

/** "1,234.50" or "1234.5" to whole paise; null when blank; undefined when not a valid amount. */
export function rupeesToPaise(text: string): number | null | undefined {
  const t = text.replace(/[,\s₹]/g, "");
  if (!t) return null;
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return undefined;
  const [whole, frac = ""] = t.split(".");
  const paise = Number(whole) * 100 + Number((frac + "00").slice(0, 2));
  return Number.isSafeInteger(paise) ? paise : undefined;
}

/** Units as the exact decimal the server stores: up to 8 places, no commas. */
export function cleanUnits(text: string): string | undefined {
  const t = text.replace(/[,\s]/g, "");
  return /^\d+(\.\d{1,8})?$/.test(t) && Number(t) > 0 ? t : undefined;
}

function AddHoldingForm({ revision }: { revision: number }) {
  const [account, setAccount] = useState("");
  const [name, setName] = useState("");
  const [asset, setAsset] = useState("");
  const [units, setUnits] = useState("");
  const [code, setCode] = useState("");
  const [price, setPrice] = useState("");
  const [cost, setCost] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const key = useRef({ sig: "", key: newKey() });

  async function save() {
    setMsg(null); setDone(null);
    const u = cleanUnits(units);
    const p = rupeesToPaise(price);
    const c = rupeesToPaise(cost);
    if (!account.trim() || !name.trim()) { setMsg("Enter where you hold it and its name."); return; }
    if (u === undefined) { setMsg("Enter the number of units, for example 125.5."); return; }
    if (p === undefined || c === undefined) { setMsg("Enter amounts in rupees, for example 1,250.50."); return; }
    const body = {
      reason: "Owner added a holding", expected_revision: revision,
      account_ref: account.trim(), instrument_id: name.trim(), units: u,
      asset_class: asset || null, fund_code: code.trim() || null, price_paise: p, cost_basis_paise: c,
    };
    const sig = JSON.stringify(body);
    if (key.current.sig !== sig) key.current = { sig, key: newKey() };
    setBusy(true);
    const r = await api("/portfolio/holdings/add", { method: "POST", body: { ...body, idempotency_key: key.current.key } });
    setBusy(false);
    if (r.ok) {
      setDone(`Added ${name.trim()}.`);
      setAccount(""); setName(""); setAsset(""); setUnits(""); setCode(""); setPrice(""); setCost("");
      holdingsChanged();
      return;
    }
    setMsg(r.status === 409 && /already/.test(r.error ?? "") ? r.error! : r.status === 409 ? "Your holdings changed since this page loaded. Reload and try again." : r.error ?? "Could not add the holding.");
  }

  return (
    <div className="pf-add-form">
      <p className="an-card-sub">Add a mutual fund, stock or other holding you own. For a mutual fund, its AMFI scheme code or ISIN lets us show its current value from AMFI's daily NAV.</p>
      <div className="pf-add-grid">
        <Field label="Where you hold it" id="pf_add_acc" hint="For example Groww, Zerodha or your bank">
          <TextInput value={account} maxLength={80} autoComplete="off" onChange={(e) => setAccount(e.target.value)} />
        </Field>
        <Field label="Fund or stock name" id="pf_add_name">
          <TextInput value={name} maxLength={80} autoComplete="off" onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Type" id="pf_add_type" optional>
          <Select value={asset} onChange={(e) => setAsset(e.target.value)} options={ASSET_OPTIONS} />
        </Field>
        <Field label="Units you hold" id="pf_add_units">
          <TextInput value={units} inputMode="decimal" maxLength={30} autoComplete="off" onChange={(e) => setUnits(e.target.value)} />
        </Field>
        <Field label="AMFI scheme code or ISIN" id="pf_add_code" optional hint="Mutual funds only. It is on your account statement.">
          <TextInput value={code} maxLength={20} autoComplete="off" spellCheck={false} onChange={(e) => setCode(e.target.value)} />
        </Field>
        <Field label="Price per unit today (₹)" id="pf_add_price" optional hint="Used when AMFI has no price, for example for stocks">
          <TextInput value={price} inputMode="decimal" maxLength={20} autoComplete="off" onChange={(e) => setPrice(e.target.value)} />
        </Field>
        <Field label="Amount you invested (₹)" id="pf_add_cost" optional hint="Lets us show your gain or loss">
          <TextInput value={cost} inputMode="decimal" maxLength={20} autoComplete="off" onChange={(e) => setCost(e.target.value)} />
        </Field>
      </div>
      <Button size="sm" loading={busy} loadingLabel="Adding…" disabled={busy} onClick={save}>Add holding</Button>
      {msg ? <p className="pf-cv-err" role="alert">{msg}</p> : null}
      {done ? <p className="pf-add-done" role="status">{done}</p> : null}
      <p className="pf-cv-hint">Adding keeps your other holdings and saves your list as confirmed today. Each holding keeps its own price date.</p>
    </div>
  );
}

function RemoveHolding({ row, revision }: { row: any; revision: number }) {
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const key = useRef(newKey());
  async function remove() {
    setBusy(true); setMsg(null);
    const r = await api("/portfolio/holdings/remove", { method: "POST", body: {
      expected_revision: revision, idempotency_key: key.current, reason: "Owner removed a holding",
      account_ref: row.account_ref, instrument_id: row.instrument_id } });
    setBusy(false);
    if (r.ok) { holdingsChanged(); return; }
    key.current = newKey();
    setMsg(r.status === 409 ? "Your holdings changed since this page loaded. Reload and try again." : r.error ?? "Could not remove the holding.");
  }
  return (
    <div className="pf-remove">
      {!ask ? <Button variant="ghost" size="sm" onClick={() => setAsk(true)}>Remove</Button> : (
        <span className="pf-remove-ask">
          Remove {row.instrument_id} from your list?{" "}
          <Button variant="secondary" size="sm" loading={busy} loadingLabel="Removing…" disabled={busy} onClick={remove}>Yes, remove</Button>{" "}
          <Button variant="ghost" size="sm" disabled={busy} onClick={() => setAsk(false)}>Keep it</Button>
        </span>
      )}
      {msg ? <p className="pf-cv-err" role="alert">{msg}</p> : null}
    </div>
  );
}

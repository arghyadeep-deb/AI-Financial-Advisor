import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { api, contributionReason, contributionState, loadLast, loadProfile, runAnalysis, section, state } from "../lib";
import { formatDate, formatINR, indianizeText } from "../format";
import { Banner, Button, Checkbox, EmptyState, Field, LinkButton, MoneyInput, PageHeader, SkeletonRows, StatusDot, StatusLine, Table, TextInput, toast } from "../ui";
import { Section, SectionCard, focusFirst, toPaise, todayISO, useIsMounted } from "./money/common";
import "./money/money.css";
import "./money/credit.css";
import { CARD_FIXTURE, CardResults, fixtureEnabled } from "./money/CardProduct";
import { EvidenceFields, EvidenceSummary, blankEvidence, evidenceBody, scoreRange, type Evidence } from "./money/CreditEvidence";

type Manual = { latest: any; history: any[]; provider: { status: string } };

// Model text sometimes carries a Python list ("['a', 'b']"); show it as plain words.
const plain = (t: unknown) => indianizeText(String(t).replace(/\[([^\[\]]*)\]/g, (_m, inner: string) => inner.replace(/['"]/g, "").replace(/\s*,\s*/g, ", ")));
const words = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
const arr = (v: unknown): string[] => (Array.isArray(v) ? v.map(String) : []);

/** The score the analysis reads lives on the profile. Keep it in step with a new dated entry, when the profile can take it. */
async function syncProfileScore(p: any, score: number | null): Promise<"saved" | "unchanged" | "skipped"> {
  if (!p || (p.needs_reentry || []).length) return "skipped";
  const m = (paise: unknown, rupees: unknown) => (typeof paise === "number" ? paise : toPaise(typeof rupees === "number" ? rupees : null));
  const inc = m(p.monthly_income_paise, p.monthly_income), exp = m(p.monthly_expenses_paise, p.monthly_expenses);
  const sav = m(p.existing_savings_paise, p.existing_savings), inv = m(p.existing_investments_paise, p.existing_investments), debt = m(p.existing_debts_paise, p.existing_debts);
  if ([inc, exp, sav, inv, debt].some((v) => v === null) || !p.age) return "skipped";
  if ((p.credit_score ?? null) === score) return "unchanged";
  const str = (paise: number | null) => ((paise as number) / 100).toFixed(2);
  const pay = m(p.monthly_debt_payment_paise, p.monthly_debt_payment);
  const r = await api("/profile", { method: "POST", body: {
    age: p.age, employment_type: p.employment_type, risk_tolerance: p.risk_tolerance, investment_horizon: p.investment_horizon,
    monthly_income: str(inc), monthly_expenses: str(exp), existing_savings: str(sav), existing_investments: str(inv), existing_debts: str(debt),
    monthly_debt_payment: pay === null ? null : str(pay), monthly_credit_spend: ((p.monthly_credit_spend ?? 0) as number).toFixed(2),
    credit_score: score, financial_goals: p.financial_goals || [], top_spend_categories: p.top_spend_categories || [], expected_revision: p.revision,
  } });
  if (!r.ok) return "skipped";
  state.profile = r.data; state.last = null;
  return "saved";
}

function BulletList({ items }: { items: string[] }) {
  if (!items.length) return null;
  return <ul className="mn-bullets">{items.map((x, i) => <li key={i}>{plain(x)}</li>)}</ul>;
}

function Matches({ cr }: { cr: any }) {
  const recs: any[] = cr.recommendations || [];
  const pitfalls = arr(cr.avoid_pitfalls);
  return (
    <div className="mn-stack">
      {cr.credit_score_status === "unknown"
        ? <Banner kind="info">Your credit score is unknown, so eligibility is not assumed. Cards below may need a check with the issuer.</Banner> : null}
      {!recs.length ? <Banner kind="info">No card matches were produced.</Banner> : (
        <>
          <CardResults cards={recs} />
          <p className="mn-note">These are matches from your spending, not offers. Eligibility is our estimate; only the issuer decides.</p>
        </>
      )}
      {cr.strategy_note ? <div className="mn-stack-sm"><h3 className="mn-form-title">Strategy</h3><p>{plain(cr.strategy_note)}</p></div> : null}
      {pitfalls.length ? <div className="mn-stack-sm"><h3 className="mn-form-title">Pitfalls to avoid</h3><BulletList items={pitfalls} /></div> : null}
    </div>
  );
}

export function Credit() {
  const mounted = useIsMounted();
  const [ready, setReady] = useState(false);
  const [p, setP] = useState<any>(null);
  const [manual, setManual] = useState<Manual | null>(null);
  const [manualErr, setManualErr] = useState<string | null>(null);
  const [last, setLast] = useState<any>(null);
  const [tab, setTab] = useState<"score" | "cards">("score");
  const [evidence, setEvidence] = useState<Evidence>(blankEvidence());
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  // score entry
  const [score, setScore] = useState("");
  const [unk, setUnk] = useState(false);
  const [when, setWhen] = useState(todayISO());
  const [label, setLabel] = useState("");
  const [scoreErr, setScoreErr] = useState<Record<string, string>>({});
  const [msMsg, setMsMsg] = useState<{ kind: "ok" | "bad" | "warn"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  // card finder
  const [spend, setSpend] = useState<number | null>(null);
  const [cats, setCats] = useState("");
  const [ccScore, setCcScore] = useState("");
  const [ccUnk, setCcUnk] = useState(true);
  const [ccErr, setCcErr] = useState<Record<string, string>>({});
  const [running, setRunning] = useState(false);
  const [runErr, setRunErr] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);

  const loadManual = useCallback(async () => {
    const r = await api("/credit/manual");
    if (!mounted.current) return null;
    if (r.ok) { setManual(r.data); setManualErr(null); return r.data as Manual; }
    setManualErr(r.error); return null;
  }, [mounted]);

  useEffect(() => {
    (async () => {
      const [prof, l, m] = await Promise.all([loadProfile(true), loadLast(true), loadManual()]);
      if (!mounted.current) return;
      setP(prof); setLast(l);
      if (prof) {
        setSpend(typeof prof.monthly_credit_spend === "number" ? prof.monthly_credit_spend : null);
        setCats((prof.top_spend_categories || []).join(", "));
        const s = prof.credit_score ?? (m && m.latest.status !== "unknown" ? m.latest.score : null);
        setCcScore(s ? String(s) : ""); setCcUnk(!s);
      }
      setReady(true);
    })();
  }, [loadManual, mounted]);

  async function saveEntry(e: FormEvent) {
    e.preventDefault();
    if (saving) return;
    setMsMsg(null);
    const errs: Record<string, string> = {};
    const n = Number(score);
    const [lo, hi] = scoreRange(evidence);
    if (!unk && (!/^\d+$/.test(score.trim()) || n < lo || n > hi)) errs.ms_score = `Enter a score from ${lo} to ${hi}, or tick "I don't know it".`;
    if (!when) errs.ms_date = "Choose the date of this score.";
    else if (when > todayISO()) errs.ms_date = "The date can't be in the future.";
    setScoreErr(errs);
    if (Object.keys(errs).length) { focusFirst(Object.keys(errs)); return; }
    const ev = evidenceBody(evidence);
    if ("error" in ev) { setMsMsg({ kind: "bad", text: ev.error }); return; }
    const body: Record<string, unknown> = { as_of: when, ...ev.body };
    if (!unk) body.score = n;
    if (label.trim()) body.bureau_label = label.trim();
    setSaving(true);
    const r = await api("/credit/manual", { method: "POST", body });
    if (!mounted.current) return;
    if (!r.ok) { setSaving(false); setMsMsg({ kind: "bad", text: r.error || "The entry could not be saved." }); return; }
    const sync = await syncProfileScore(p, unk ? null : n);
    await loadManual();
    if (sync === "saved") { const fresh = await loadProfile(true); if (mounted.current) setP(fresh); }
    if (!mounted.current) return;
    setSaving(false);
    if (!unk) { setCcScore(String(n)); setCcUnk(false); } else { setCcScore(""); setCcUnk(true); }
    setScore(""); setUnk(false); setLabel(""); setEvidence(blankEvidence());
    toast("Credit entry saved.");
    setMsMsg(sync === "saved"
      ? { kind: "ok", text: "Saved, and your profile now carries this score. Run your analysis again to see it on Health." }
      : sync === "unchanged" ? { kind: "ok", text: "Saved." }
      : { kind: "warn", text: "Saved here. Your profile is not complete, so analysis still treats the score as unknown until you finish it." });
  }

  async function findCards() {
    if (running) return;
    setRunErr(null);
    const errs: Record<string, string> = {};
    if (spend === null) errs.cc_spend = "Enter your monthly card spend. Use 0 if you have no card.";
    if (!ccUnk && ccScore.trim() !== "" && (!/^\d+$/.test(ccScore.trim()) || Number(ccScore) < 300 || Number(ccScore) > 900)) errs.cc_score = "Enter a score from 300 to 900, or tick the box.";
    setCcErr(errs);
    if (Object.keys(errs).length) { focusFirst(Object.keys(errs)); return; }
    setRunning(true);
    const r = await runAnalysis("credit", {
      monthly_credit_spend: String(spend), top_spend_categories: words(cats),
      credit_score: ccUnk || ccScore.trim() === "" ? null : Number(ccScore),
    });
    if (!mounted.current) return;
    setRunning(false);
    if (r.ok) setResult(r.data); else setRunErr(r.error || "The search could not run.");
  }

  if (!ready) {
    return (<><PageHeader title="Credit" subtitle="Record your credit score with its date, and see card matches when your numbers support it." /><div aria-busy="true"><SkeletonRows rows={4} /></div></>);
  }

  const latest = manual?.latest;
  const history = (manual?.history || []).filter((h) => h.id);
  const saved = section("credit");
  const shown = result ? result.results?.credit : saved;
  const info = result || last;
  const snap = result ? result.snapshot : last?.snapshot;
  const capacity = contributionState(snap);
  const degraded = info && (info.status === "degraded" || info.status === "partial") && (result || saved);
  const profileScoreNoEntry = p?.credit_score && (!latest || latest.status === "unknown" || latest.score !== p.credit_score);

  let cards: ReactNode;
  if (!p) cards = null;
  else if ((result || shown || last?.found) && capacity === "unknown") {
    cards = <Banner kind="info" lead="Your investment capacity is unknown." action={<a href="#/profile">Open profile</a>}>
      {contributionReason(snap)} No card recommendations are shown until capacity is known.
    </Banner>;
  } else if (capacity === "none") {
    cards = <Banner kind="info" lead="No card recommendations right now.">Your numbers leave nothing spare each month, so adding a new card is not advised yet.</Banner>;
  } else if (shown) {
    cards = (
      <div className="mn-stack">
        {result?.is_scenario ? <Banner kind="info" lead="What-if result.">Calculated from the values you typed. Your saved profile and saved results are unchanged.</Banner> : null}
        {!result && last?.stale ? <Banner kind="warn" lead="Out of date.">Your profile changed after this analysis. Run it again to refresh.</Banner> : null}
        <Matches cr={shown} />
      </div>
    );
  } else if (result) cards = <Banner kind="warn">No result returned.</Banner>;
  else cards = <p className="mn-note-2">No saved card analysis yet. Use the form above, or run a full analysis from the dashboard.</p>;

  return (
    <>
      <PageHeader title="Credit" subtitle="Track your credit score, and compare cards when your numbers support it."
        status={degraded ? <StatusLine title="Partly automatic.">Fixed rules only. The numbers shown are the checked ones.</StatusLine> : undefined} />
      <div className="cr-tabs" role="tablist" aria-label="Credit sections">
        {(["score", "cards"] as const).map((t, i) => (
          <button key={t} ref={(el) => { tabRefs.current[i] = el; }} type="button" role="tab" id={"cr-tab-" + t} aria-controls={"cr-panel-" + t} aria-selected={tab === t} tabIndex={tab === t ? 0 : -1} className="cr-tab"
            onClick={() => setTab(t)}
            onKeyDown={(e: KeyboardEvent<HTMLButtonElement>) => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); const n = 1 - i; setTab(n === 0 ? "score" : "cards"); tabRefs.current[n]?.focus(); } }}>
            {t === "score" ? "Credit score" : "Card comparison"}
          </button>
        ))}
      </div>
      <SectionCard>
        <div role="tabpanel" id={"cr-panel-" + tab} aria-labelledby={"cr-tab-" + tab}>
        {tab === "score" ? (
        <Section id="c-score" title="Your credit score" hint="Enter the score you were shown, and when. It is kept as you report it and is never checked or updated for you.">
          {manualErr ? <Banner kind="bad">{manualErr}</Banner> : latest ? (
            latest.status === "unknown" ? (
              p?.credit_score ? (
                <div className="mn-stack-sm">
                  <p className="cr-score">From your profile: <strong>{p.credit_score}</strong> <span className="mn-note-2">(self-reported, not checked with a bureau)</span></p>
                  <p><StatusDot status="neutral">No date yet</StatusDot></p>
                  <p className="mn-note">Add a dated entry below so Advisor can tell you when this score is out of date.</p>
                </div>
              ) : (
              <div className="mn-stack-sm">
                <p className="mn-strong">No credit score on record. We never guess one.</p>
                <StatusDot status="neutral" />
              </div>
              )
            ) : (
              <div className="mn-stack-sm">
                <p className="cr-score">Your entry: <strong>{latest.score}</strong> <span className="mn-note-2">(self-reported, not checked with a bureau)</span></p>
                <p className="mn-note-2">as of {formatDate(latest.as_of)}{latest.bureau_label ? ", from " + latest.bureau_label : ""}</p>
                <p><StatusDot status={latest.status === "stale" ? "warn" : "ok"}>{latest.status === "stale" ? "Out of date" : "Current"}</StatusDot></p>
                <p className="mn-note">{latest.note}</p>
                <EvidenceSummary entry={latest} />
              </div>
            )
          ) : null}
          {profileScoreNoEntry && latest && latest.status !== "unknown" ? <p className="mn-note-2">Your profile says {p.credit_score}, which differs from your latest dated entry ({latest.score}). Update whichever one is out of date.</p> : null}
          {profileScoreNoEntry && !latest && !manualErr ? <p className="mn-note-2">Your profile has a score of {p.credit_score} with no date yet. Add a dated entry below to track how old it is.</p> : null}
          <p className="mn-note">Automatic credit-bureau lookup: {manual?.provider.status === "disabled" ? "not available yet." : manual?.provider.status}</p>

          <form className="mn-form" onSubmit={saveEntry} noValidate aria-label="Add a credit score entry">
            <div className="mn-grid">
              <Field label={`Credit score (${scoreRange(evidence)[0]} to ${scoreRange(evidence)[1]})`} id="ms_score" error={scoreErr.ms_score}>
                <TextInput inputMode="numeric" disabled={unk} value={unk ? "" : score} onChange={(e) => setScore(e.target.value.replace(/\D/g, "").slice(0, 5))} />
              </Field>
              <Field label="Date of this score" id="ms_date" error={scoreErr.ms_date}>
                <TextInput type="date" max={todayISO()} value={when} onChange={(e) => setWhen(e.target.value)} />
              </Field>
              <Field label="Where it came from" id="ms_label" optional>
                <TextInput maxLength={40} autoComplete="off" value={label} onChange={(e) => setLabel(e.target.value)} />
              </Field>
              <div className="mn-span">
                <Checkbox id="ms_unknown" label="I don't know it" checked={unk} onChange={(e) => setUnk(e.target.checked)} />
              </div>
            </div>
            <EvidenceFields value={evidence} onChange={setEvidence} />
            <div className="mn-actions">
              <Button type="submit" variant="primary" loading={saving} loadingLabel="Saving…">Save entry</Button>
            </div>
            {msMsg ? <Banner kind={msMsg.kind}>{msMsg.text}</Banner> : null}
          </form>

          {history.length > 1 ? (
            <Table caption="Earlier entries" minWidth={420} columns={[
              { key: "as_of", header: "Date", rowHeader: true, render: (r: any) => formatDate(r.as_of) },
              { key: "score", header: "Score", align: "right", render: (r: any) => (r.score === null ? "Unknown" : String(r.score)) },
              { key: "bureau_label", header: "Source", render: (r: any) => r.bureau_label || "Not stated" },
            ]} rows={history.slice(1, 11)} getKey={(r: any) => r.id} />
          ) : null}
        </Section>
        ) : (
        <Section id="c-cards" title="Card comparison" hint="Estimates from your spending, separate from your score. Not an offer and not a bureau check. Nothing here changes your saved profile.">
          {!p ? (
            <EmptyState as="h3" title="Complete your profile first" framed={false}
              actions={<LinkButton variant="primary" href="#/profile">Go to profile</LinkButton>}>
              <p>Card matches use your spending and income, and we do not guess them.</p>
            </EmptyState>
          ) : (
            <>
              <div className="mn-grid">
                <Field label="Monthly card spend" id="cc_spend" error={ccErr.cc_spend}>
                  <MoneyInput value={spend} onChange={setSpend} decimals />
                </Field>
                <Field label="Top categories (comma separated)" id="cc_cats" optional>
                  <TextInput value={cats} onChange={(e) => setCats(e.target.value)} />
                </Field>
                <Field label="Credit score" id="cc_score" error={ccErr.cc_score}>
                  <TextInput inputMode="numeric" disabled={ccUnk} value={ccUnk ? "" : ccScore} onChange={(e) => setCcScore(e.target.value.replace(/\D/g, "").slice(0, 3))} />
                </Field>
                <div className="mn-span">
                  <Checkbox id="cc_unknown" label="I don't know my credit score" checked={ccUnk} onChange={(e) => setCcUnk(e.target.checked)} />
                </div>
              </div>
              <div className="mn-actions">
                <Button variant="secondary" loading={running} loadingLabel="Working…" onClick={() => void findCards()}>Find cards (what-if on these inputs)</Button>
              </div>
              <div aria-live="polite">{runErr ? <Banner kind="bad">{runErr}</Banner> : null}</div>
              {cards}
            </>
          )}
          {fixtureEnabled() ? (
            <div className="cp-preview">
              <p className="cp-preview-label">Development preview: fictional cards for layout review. These are not recommendations and do not come from your data.</p>
              <CardResults cards={CARD_FIXTURE} />
            </div>
          ) : null}
        </Section>
        )}
        </div>
      </SectionCard>
      <p className="mn-note cr-disclaimer">Educational estimates from the information you entered. Not licensed investment, tax or credit advice.</p>
    </>
  );
}

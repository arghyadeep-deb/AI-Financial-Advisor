import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { api, contributionReason, contributionState, loadLast, loadProfile, runAnalysis, section, state } from "../lib";
import { formatDate, formatINR, indianizeText } from "../format";
import { Banner, Button, Checkbox, EmptyState, Field, LinkButton, MoneyInput, PageHeader, SkeletonRows, StatusDot, StatusLine, Table, TextInput, toast } from "../ui";
import { Section, SectionCard, focusFirst, toPaise, todayISO, useIsMounted } from "./money/common";
import "./money/money.css";
import "./money/credit.css";
import { CARD_FIXTURE, CardResults, fixtureEnabled } from "./money/CardProduct";
import { EvidenceFields, EvidenceSummary, blankEvidence, evidenceBody, scoreRange, type Evidence } from "./money/CreditEvidence";
import { CREDIT_BANDS, CREDIT_STALE_DAYS, HEALTH_POINT_BANDS, bandLine, freshnessLine, healthLine, mismatchLine, profileCreditSpend, sourceLine, statusWord, type ShownScore } from "./money/creditShown";

type Manual = { latest: any; history: any[]; shown?: ShownScore; provider: { status: string } };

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
    monthly_debt_payment: pay === null ? null : str(pay), monthly_credit_spend: profileCreditSpend(p),
    credit_score: score, financial_goals: p.financial_goals || [], top_spend_categories: p.top_spend_categories || [], expected_revision: p.revision,
  } });
  if (!r.ok) return "skipped";
  state.profile = r.data; state.last = null;
  return "saved";
}

/** True when the chosen date is before the latest dated entry: such an entry is history, not the current score. */
export function isBackdated(asOf: string, latest: any): boolean {
  return !!(asOf && latest?.as_of && asOf < String(latest.as_of));
}

function BulletList({ items }: { items: string[] }) {
  if (!items.length) return null;
  return <ul className="mn-bullets">{items.map((x, i) => <li key={i}>{plain(x)}</li>)}</ul>;
}

function Matches({ cr, nowScore = null }: { cr: any; nowScore?: number | null }) {
  const recs: any[] = cr.recommendations || [];
  const pitfalls = arr(cr.avoid_pitfalls);
  // A saved result from before a score was on the profile must not say "unknown" beside the score the page now shows.
  return (
    <div className="mn-stack">
      {cr.credit_score_status === "unknown" ? (nowScore !== null
        ? <Banner kind="info">These saved matches were worked out when no credit score was on your profile, so eligibility was not assumed. Your profile now has {nowScore}; use Find cards to compare again.</Banner>
        : <Banner kind="info">Your credit score is unknown, so eligibility is not assumed. Cards below may need a check with the issuer.</Banner>) : null}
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
  // An entry dated before the latest one is history only, unless the user explicitly asks to use it as the current score.
  const [useAsCurrent, setUseAsCurrent] = useState(false);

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
        // Same score the page shows above the form (the server picks it; see services/credit.py shown_score).
        const s = m?.shown ? (m.shown.score !== null && (m.shown.band || m.shown.source === "profile") ? m.shown.score : null)
          : prof.credit_score ?? (m && m.latest.status !== "unknown" ? m.latest.score : null);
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
    const usual = lo === 300 && hi === 900;   // the profile and the health score take 300 to 900 scores only
    // The server says whether a newer-dated entry exists; a backdated entry never replaces the current score by default.
    const backdated = typeof r.data?.backdated === "boolean" ? r.data.backdated : isBackdated(when, manual?.latest);
    const keepCurrent = backdated && !useAsCurrent;
    const sync = keepCurrent ? "backdated" : !unk && !usual ? "other_scale" : await syncProfileScore(p, unk ? null : n);
    await loadManual();
    if (sync === "saved") { const fresh = await loadProfile(true); if (mounted.current) setP(fresh); }
    if (!mounted.current) return;
    setSaving(false);
    if (!keepCurrent) { if (!unk) { setCcScore(String(n)); setCcUnk(false); } else { setCcScore(""); setCcUnk(true); } }
    setScore(""); setUnk(false); setLabel(""); setEvidence(blankEvidence()); setUseAsCurrent(false);
    toast("Credit entry saved.");
    const newer = r.data?.latest_dated;
    setMsMsg(sync === "backdated"
      ? { kind: "ok", text: "Saved to your history. It is dated before your latest entry" + (newer?.as_of ? " (" + formatDate(newer.as_of) + ")" : "") + ", so your current score and Health stay as they are." }
      : sync === "saved"
      ? { kind: "ok", text: "Saved, and your profile now carries this score. Run your analysis again to see it on Health." }
      : sync === "unchanged" ? { kind: "ok", text: "Saved." }
      : sync === "other_scale" ? { kind: "warn", text: "Saved here. It is on another scale, so your profile and Advisor's health score keep their 300 to 900 score." }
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
    return (<><PageHeader title="Credit" subtitle="Record your credit score with its date, and compare cards when your numbers support it." /><div aria-busy="true"><SkeletonRows rows={4} /></div></>);
  }

  const latest = manual?.latest;
  const history = (manual?.history || []).filter((h) => h.id);
  const saved = section("credit");
  const shown = result ? result.results?.credit : saved;
  const info = result || last;
  const snap = result ? result.snapshot : last?.snapshot;
  const capacity = contributionState(snap);
  const degraded = info && (info.status === "degraded" || info.status === "partial") && (result || saved);
  const shownScore = manual?.shown ?? null;
  const scoreDot = (st: ShownScore["status"]) => (st === "stale" ? "warn" : st === "current" ? "ok" : "neutral");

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
        <Matches cr={shown} nowScore={!result && shownScore?.counts_for_health ? shownScore.score : null} />
      </div>
    );
  } else if (result) cards = <Banner kind="warn">No result returned.</Banner>;
  else cards = <p className="mn-note-2">No saved card analysis yet. Use the form above, or run a full analysis from the dashboard.</p>;

  return (
    <>
      <PageHeader title="Credit" subtitle="Record your credit score with its date, and compare cards when your numbers support it."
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
          {manualErr ? <Banner kind="bad">{manualErr}</Banner> : shownScore ? (
            shownScore.score === null ? (
              <div className="mn-stack-sm">
                <p className="mn-strong">No score entered yet</p>
                <p>No credit score on record. We never guess one. Type in the score you were shown, with its date, to see its band here.</p>
                <StatusDot status="neutral" />
                <div className="mn-actions"><Button variant="primary" onClick={() => document.getElementById("ms_score")?.focus()}>Add your score</Button></div>
                {latest && latest.status === "unknown" && latest.as_of ? <p className="mn-note-2">Your latest entry, dated {formatDate(latest.as_of)}, says you don't know your score.</p> : null}
                <p className="mn-note">{healthLine(shownScore)}</p>
              </div>
            ) : (
              <div className="mn-stack-sm">
                <p className="cr-score">{shownScore.source === "manual" ? "Your entry" : "From your profile"}: <strong>{shownScore.score}</strong> <span className="mn-note-2">(self-reported, not checked with a bureau)</span></p>
                <p className="mn-note-2">{sourceLine(shownScore, formatDate)}</p>
                <p><StatusDot status={scoreDot(shownScore.status)}>{statusWord(shownScore)}</StatusDot></p>
                <p className="cr-band">{bandLine(shownScore)}</p>
                {shownScore.source === "manual" && latest?.note ? <p className="mn-note">{String(latest.note).replace(/ Older than \d+ days; please update it\.$/, "")}</p> : null}
                {shownScore.source === "profile" && !shownScore.mismatch ? <p className="mn-note">Add a dated entry below so Advisor can tell you when this score is out of date.</p> : null}
                {shownScore.status !== "undated" ? <p className="mn-note">{freshnessLine(shownScore, formatDate)}</p> : null}
                <p className="mn-note">{healthLine(shownScore)}{!shownScore.counts_for_health ? <> <a href="#/profile">Open profile</a></> : null}</p>
                {latest && latest.status !== "unknown" ? <EvidenceSummary entry={latest} /> : null}
              </div>
            )
          ) : null}
          {shownScore?.mismatch ? (
            <Banner kind="warn" lead="Two different scores." action={<a href="#/profile">Open profile</a>}>{mismatchLine(shownScore, formatDate)} Add a new entry below, or change your profile.</Banner>
          ) : null}
          <p className="mn-note">{manual && manual.provider.status !== "disabled"
            ? "Credit-bureau lookup: " + manual.provider.status
            : "Advisor does not connect to any credit bureau. It never pulls, checks or updates your score; it shows only the number you type here or on your profile."}</p>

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
              {isBackdated(when, latest) ? (
                <div className="mn-span">
                  <Checkbox id="ms_use_current" label="Also use this as my current score" checked={useAsCurrent} onChange={(e) => setUseAsCurrent(e.target.checked)} />
                  <p className="mn-note">This date is before your latest entry, so by default it is saved to your history only. Your current score and Health keep using the latest-dated entry.</p>
                </div>
              ) : null}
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

          <div className="mn-stack-sm cr-learn">
            <h3 className="mn-form-title">What the number means</h3>
            <ul className="mn-bullets">
              <li>A credit score is a number a credit bureau works out from your loan and card repayment record. Lenders look at it when you apply.</li>
              <li>Most Indian credit bureau scores run from 300 to 900. Higher is better.</li>
              <li>750 or more is generally seen as good in India. Each lender still sets its own rules, so no score promises a loan or a card.</li>
              <li>This is general education, not advice about your own credit.</li>
            </ul>
            <h3 className="mn-form-title">The bands Advisor uses</h3>
            <ul className="mn-bullets cr-bands">
              {CREDIT_BANDS.map((b) => <li key={b.key}><strong>{b.label}</strong>: {b.min} to {b.max}</li>)}
            </ul>
            <p className="mn-note">The Credit page, Health and the chat all use these same bands for the score you entered.</p>
            <h3 className="mn-form-title">How often to update it</h3>
            <ul className="mn-bullets">
              <li>Advisor only uses the number you type. It does not check it with a bureau and never changes it for you.</li>
              <li>Scores change as lenders report your repayments, usually month by month. Update it here every 3 months, or when you see a new report.</li>
              <li>After {CREDIT_STALE_DAYS} days Advisor marks the score out of date.</li>
            </ul>
            <h3 className="mn-form-title">What usually helps</h3>
            <ul className="mn-bullets">
              <li>Paying EMIs and card bills on time, every month. This matters most.</li>
              <li>How much of your card limits you use (card utilisation). Keeping balances under about 30% of the limit helps.</li>
              <li>How long you have had credit. Older accounts in good standing help.</li>
              <li>Your mix of credit, such as a card alongside a home or vehicle loan.</li>
              <li>Recent enquiries. Many loan or card applications in a short time can pull it down.</li>
            </ul>
            <h3 className="mn-form-title">How it counts in Advisor's health score</h3>
            <ul className="mn-bullets">
              <li>The credit part is worth 10 of the 100 health-score points, and it uses the score on your profile.</li>
              <li>{HEALTH_POINT_BANDS.map(([band, pts]) => `${band}: ${pts} points`).join(". ")}.</li>
              <li>800+ is where Advisor gives full points. A score of 750 or more is still good.</li>
              <li>These points are only how Advisor's own health score adds up. They are not a goal to chase.</li>
              <li>With no score on your profile, this part is left out and the health score is worked out from the other parts.</li>
            </ul>
            <h3 className="mn-form-title">Getting your real score</h3>
            <ul className="mn-bullets">
              <li>Advisor does not pull your score automatically. You type it in.</li>
              <li>Under RBI rules, each credit bureau in India gives you one free full credit report, with your score, once a year. Ask for it on the bureau's own website, and check the web address before you sign up.</li>
              <li>Checking your own score does not lower it.</li>
            </ul>
          </div>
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

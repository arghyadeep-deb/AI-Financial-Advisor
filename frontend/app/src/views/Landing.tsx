import { useEffect, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";
import { motion } from "motion/react";
import { currentTheme, subscribeTheme, toggleTheme, session } from "../lib";
import { LANDING_SCENARIO as sample, money } from "./landing/storyScenario";
import { SlidingMoney, useLandingReducedMotion } from "./landing/LandingMotion";
import { FinanceFeatures, MonthFlow } from "./landing/FinanceShowcase";
import "./landing.css";
import { CinematicHero, FinanceOrbit, MotionWorld, selectedLook } from "./landing/MotionWorld";
import "./landing/motion-world.css";

const expenses = sample.entries.filter(e => e.kind === "expense");
const exactMoney = (n: bigint) => money(String(n), n % 100n !== 0n);
const absolute = (value: string) => String(BigInt(value) < 0n ? -BigInt(value) : BigInt(value));
function Arrow({ diagonal = false }: { diagonal?: boolean }) {
  return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d={diagonal ? "M6 18 18 6M6 6h12v12" : "M4 12h15m-6-6 6 6-6 6"} /></svg>;
}
function Mark() {
  return <svg width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true"><path d="M5 23V9l9-5 9 5v14H5Z" stroke="currentColor" strokeWidth="1.6"/><path d="M5 14h18M10 14v9m8-9v9M14 4v10" stroke="currentColor" strokeWidth="1.6"/></svg>;
}
function jump(id: string) {
  const target = document.getElementById(id);
  target?.focus({ preventScroll: true });
  target?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
}
function LandingHeader() {
  const theme = useSyncExternalStore(subscribeTheme, currentTheme, currentTheme);
  const [menuOpen, setMenuOpen] = useState(false);
  function navigate(id: string) { setMenuOpen(false); jump(id); }
  return <header className="l3-header" onKeyDown={e => {if(e.key === 'Escape') {setMenuOpen(false); document.querySelector<HTMLButtonElement>('.l3-menu-toggle')?.focus();}}}>
    <div className="l3-container l3-header-inner">
      <a className="l3-brand" href="#/" aria-label="Advisor"><Mark /><span>Advisor</span></a>
      <nav className="l3-desktop-nav" aria-label="Landing sections">
        <button onClick={() => navigate('l3-overview')}>Overview</button>
        <button onClick={() => navigate('l3-sample')}>Sample month</button>
        <button onClick={() => navigate('l3-control')}>Pilot & data</button>
      </nav>
      <div className="l3-header-actions">
        <button className="l3-theme" aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'} onClick={toggleTheme}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">{theme === 'dark' ? <><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></> : <path d="M20 14.2A8.2 8.2 0 0 1 9.8 4 8.2 8.2 0 1 0 20 14.2Z"/>}</svg>
        </button>
        <a className="l3-login" href="#/login">Log in</a>
        <a className="l3-header-start" href={session.active ? '#/dashboard' : '#/signup'}>{session.active ? 'Dashboard' : 'Create pilot account'}<Arrow /></a>
        <button className="l3-menu-toggle" aria-label="Landing menu" aria-expanded={menuOpen} aria-controls="l3-mobile-nav" onClick={() => setMenuOpen(!menuOpen)}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d={menuOpen ? 'm6 6 12 12M6 18 18 6' : 'M4 7h16M4 12h16M4 17h16'}/></svg>
        </button>
      </div>
    </div>
    <nav id="l3-mobile-nav" className="l3-mobile-nav l3-container" aria-label="Mobile landing sections" hidden={!menuOpen}>
      <button onClick={() => navigate('l3-overview')}>Overview</button>
      <button onClick={() => navigate('l3-sample')}>Sample month</button>
      <button onClick={() => navigate('l3-control')}>Pilot & data</button>
      <a href="#/signup">Create pilot account<Arrow /></a>
    </nav>
  </header>;
}
function PlanPlate() {
  const reduced = useLandingReducedMotion();
  const [run, setRun] = useState(0);
  const [stage, setStage] = useState(5);
  const deductions = [
    ['Everyday spending', sample.expenses],
    ['Debt payment', sample.debt],
    ['Emergency savings', sample.reserve],
    ['Extra cash buffer', sample.buffer],
  ];
  const balances = [sample.income, ...deductions.map((_, i) => String(
    BigInt(sample.income) - deductions.slice(0, i + 1).reduce((sum, row) => sum + BigInt(row[1]), 0n)
  ))];
  const labels = ['Monthly income', 'After everyday spending', 'After the debt payment', 'After emergency savings', 'Left in this example'];
  useEffect(() => {
    if (reduced || document.hidden) { setStage(5); return; }
    setStage(0);
    const timers = [1,2,3,4,5].map(i => window.setTimeout(() => setStage(i), 650 + i * 450));
    const finish = () => { if (document.hidden) { timers.forEach(clearTimeout); setStage(5); } };
    document.addEventListener('visibilitychange', finish);
    return () => { timers.forEach(clearTimeout); document.removeEventListener('visibilitychange', finish); };
  }, [run, reduced]);
  return <div className="l3-plan-plate l3-hero-plate">
    <div className="l3-plate-top"><span><Mark />A month, accounted for</span><span>Fictional January</span></div>
    <dl className="l3-plate-ledger">
      <div className="l3-plate-income"><dt>Monthly income</dt><dd>{money(sample.income)}</dd></div>
      {deductions.map(([label, amount], i) => <div key={label} className={stage === i + 1 ? 'l3-deduction is-current' : 'l3-deduction'}><dt>{label}</dt><dd>−{money(amount)}</dd></div>)}
      <div className="l3-plate-result"><dt><span className="sr-only">Left in this example</span><span aria-hidden="true">{labels[Math.min(stage,4)]}</span></dt><dd><SlidingMoney value={money(balances[Math.min(stage,4)])} accessibleValue={money(sample.contribution)}/></dd></div>
    </dl>
    <div className="l3-plate-bottom"><p className="l3-plate-foot">A sample calculation, not an investment recommendation</p><button type="button" className="l3-replay" onClick={() => setRun(n => n + 1)} disabled={reduced} aria-label="Replay sample calculation"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d="M4 11a8 8 0 1 1 1 5M4 4v7h7"/></svg><span>Replay</span></button></div>
  </div>;
}
function HeroScene() {
  return <div className="l3-scene l4-app-frame" role="group" aria-label="Fictional January plan from 80,000 income to 29,250 remaining"><div className="l4-app-chrome"><span><Mark/>Advisor<span className="l4-app-divider">/</span>Monthly overview</span><span>Fictional figures · no account needed</span></div><div className="l4-app-body"><MonthFlow/><PlanPlate /></div></div>;
}
const demoTabs = [{label:'Transactions',copy:'Start with the entries'}, {label:'Spending',copy:'See where the money goes'}, {label:'Plan',copy:'Understand what is left'}];
function Transactions() {
  return <div className="l3-transactions"><div className="l3-panel-heading"><h3>The month, line by line</h3><span>January · fictional ledger</span></div><table><caption className="sr-only">Seven fictional statement entries</caption><thead><tr><th>Entry</th><th>Source</th><th>Amount</th></tr></thead><tbody>{sample.entries.map(e => <tr key={e.id}><td><span className={'l3-entry-icon l3-entry-' + e.kind} aria-hidden="true">{e.kind === 'income' ? <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.4"><path d="M10 3v13m-5-5 5 5 5-5"/></svg> : <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.4"><path d="M4 10h12m-5-5 5 5-5 5"/></svg>}</span><span>{e.label}{e.kind === 'transfer' ? <small>Own-account transfer · excluded</small> : e.kind === 'debt' ? <small>Counted separately from spending</small> : null}</span></td><td>{e.id}<small>row {e.row}</small></td><td>{money(e.amount)}</td></tr>)}</tbody></table><div className="l3-balance-check"><span>Opening {money(sample.opening)}</span><span>Closing {money(sample.closing)}</span></div></div>;
}
function Spending() {
  return <div className="l3-spend-panel"><div className="l3-panel-heading"><h3>Everyday spending</h3><span>4 categories · same fictional month</span></div><div className="l3-spend-total"><strong>{money(sample.expenses)}</strong><span>in categorised expenses</span></div><div className="l3-spend-chart">{expenses.map((e,i) => <div className="l3-spend-row" key={e.id}><div><span>{e.label}</span><strong>{money(absolute(e.amount))}</strong></div><svg viewBox="0 0 500 9" preserveAspectRatio="none" aria-hidden="true"><rect width="500" height="9" rx="4.5"/><rect className={'l3-category-' + i} width={Number(-BigInt(e.amount))*500/1500000} height="9" rx="4.5"/></svg><small>{e.id} · row {e.row}</small></div>)}</div><p className="l3-panel-note">The {money(sample.transfer)} own-account transfer is excluded. Debt payments are shown separately.</p></div>;
}
function PlanDemo() {
  return <div className="l3-plan-demo"><div className="l3-panel-heading"><h3>From spending to a plan</h3><span>Illustrative rules · no recommendation</span></div><dl className="l3-demo-ledger"><div><dt>Income</dt><dd>{money(sample.income)}</dd></div><div><dt>Spending</dt><dd>−{money(sample.expenses)}</dd></div><div><dt>Debt payment</dt><dd>−{money(sample.debt)}</dd></div><div className="l3-ledger-break"><dt>Left before reserves</dt><dd>{money(sample.beforeReserves)}</dd></div><div><dt>Emergency savings</dt><dd>−{money(sample.reserve)}</dd></div><div><dt>Extra cash buffer</dt><dd>−{money(sample.buffer)}</dd></div><div className="l3-demo-result"><dt>Left in this example</dt><dd>{money(sample.contribution)}</dd></div></dl><p className="l3-panel-note">An example to inspect, not an instruction to invest. Your own inputs and suitability may change the result.</p></div>;
}
function SampleJourney({active,setActive}:{active:number;setActive:(value:number)=>void}) {
  const reduced = useLandingReducedMotion();
  const buttons = useRef<(HTMLButtonElement|null)[]>([]);
  function select(i:number) { setActive(i); }
  function key(e:KeyboardEvent<HTMLButtonElement>,i:number) { const next = e.key === 'ArrowDown' || e.key === 'ArrowRight' ? (i+1)%3 : e.key === 'ArrowUp' || e.key === 'ArrowLeft' ? (i+2)%3 : e.key === 'Home' ? 0 : e.key === 'End' ? 2 : null; if(next !== null) { e.preventDefault(); select(next); buttons.current[next]?.focus(); } }
  return <section className="l3-section l3-journey" aria-labelledby="l3-sample"><div className="l3-container"><div className="l3-section-heading"><h2 id="l3-sample" tabIndex={-1}>A month of money.<br/><span>One connected picture.</span></h2><p>Follow one fictional month from the first entry to the amount left for a plan. Nothing gets lost between the numbers.</p></div><div className="l3-journey-layout"><div className="l3-journey-controls"><div className="l3-journey-tabs" role="tablist" aria-orientation="horizontal" aria-label="Sample month stages">{demoTabs.map((t,i) => <button ref={el=>{buttons.current[i]=el;}} type="button" role="tab" id={'l3-tab-'+i} aria-controls="l3-demo-panel" aria-selected={active===i} tabIndex={active===i?0:-1} key={t.label} onClick={()=>select(i)} onKeyDown={e=>key(e,i)}><span className="l3-step-dot" aria-hidden="true">{i+1}</span><span><strong>{t.label}</strong><small>{t.copy}</small></span><Arrow />{active===i && <motion.span className="l3-tab-indicator" layoutId="landing-sample-tab" transition={{duration:reduced?0:.24,ease:[.16,1,.3,1]}} aria-hidden="true"/>}</button>)}</div><p className="l3-sample-caption">Explore at your own pace. All figures are fictional.</p></div><div className={'l3-demo-frame l3-view-'+active}><div className="l3-demo-chrome"><span><Mark/>Advisor / sample month</span><span className="l3-demo-indicator">{active+1} of 3</span></div><div role="tabpanel" id="l3-demo-panel" aria-labelledby={'l3-tab-'+active} tabIndex={0}><div key={active} className="l3-panel-enter">{active===0?<Transactions/>:active===1?<Spending/>:<PlanDemo/>}</div></div></div></div></div></section>;
}
function ReserveLab() {
  const [months,setMonths] = useState(12);
  const gap = BigInt(sample.gap);
  const reserve = (gap+BigInt(months)-1n)/BigInt(months);
  const after = BigInt(sample.beforeReserves)-reserve;
  const capacity = after>0n?after*9n/10n:0n;
  const buffer = after>0n?after-capacity:0n;
  return <section className="l3-section l3-reserve-section" aria-labelledby="l3-reserve-title"><div className="l3-container l3-reserve-layout"><div className="l3-reserve-copy"><h2 id="l3-reserve-title" tabIndex={-1}>Build emergency savings<br/>at your own pace</h2><p>Emergency savings help cover unexpected costs. Try spreading the sample savings gap over more or fewer months to see what remains.</p><div className="l3-reserve-proof"><span>Sample emergency savings</span><strong>{money(sample.savings)}</strong><span>Six months of sample expenses</span><strong>{money(sample.target)}</strong></div><p className="l3-quiet">This changes the fictional example only. It does not save a plan or recommend an investment.</p></div><div className="l3-reserve-lab"><div className="l3-lab-top"><h3>Try an emergency savings plan</h3><span>Fictional example</span></div><div className="l3-target-progress"><div className="l3-target-labels"><span>Saved</span><span>Target</span></div><svg viewBox="0 0 400 32" role="img" aria-label="120,000 saved toward a 210,000 sample reserve target"><path className="l3-target-track" d="M8 16h384"/><path className="l3-target-filled" d="M8 16h219.43"/><path className="l3-target-mark" d="M8 4v24m219.43-24v24M392 4v24"/></svg></div><label className="l3-range-label" htmlFor="l3-months"><span>Spread the {money(sample.gap)} gap over</span><strong><output htmlFor="l3-months">{months}</output> months</strong></label><input id="l3-months" type="range" min="6" max="24" step="1" value={months} onChange={e=>setMonths(Number(e.target.value))}/><div className="l3-range-ends" aria-hidden="true"><span>6 months</span><span>24 months</span></div><dl className="l3-lab-ledger"><div><dt>Left before reserves</dt><dd>{money(sample.beforeReserves)}</dd></div><div><dt>Add to emergency savings</dt><dd>−<SlidingMoney value={exactMoney(reserve)}/></dd></div><div><dt>Extra 10% buffer</dt><dd>−<SlidingMoney value={exactMoney(buffer)}/></dd></div></dl><div className="l3-lab-result" aria-live="polite" aria-atomic="true"><span>Left in this example</span><strong><SlidingMoney value={exactMoney(capacity)}/></strong></div><div className="l3-lab-bottom"><details><summary>See the calculation</summary><p>Emergency savings target = 6 × {money(sample.expenses)} expenses. Gap = target − {money(sample.savings)} savings. Monthly savings = gap ÷ {months}, rounded up to the next paise. Amount left = 90% of what remains after adding to savings; the rest stays as an extra cash buffer. Illustrative rules, not personalised advice.</p></details><button type="button" onClick={()=>setMonths(12)} disabled={months===12}>Reset example</button></div></div></div></section>;
}
const questions = [
  {title:'What can I do in the pilot?',body:'Create a test profile and enter fictional monthly income, expenses, debts and savings manually. Review the resulting spending and planning figures. General bank-PDF upload and live bank connections are not available in this pilot.'},
  {title:'How does this sample work?',body:'The sample uses seven fictional transactions. Spending and debt are counted separately; a transfer between your own accounts is not counted as spending. Each row has a source reference so you can follow the calculation. The sample does not create an account or save a plan.'},
  {title:'What does the AI do?',body:'Fixed rules calculate the financial figures. Optional AI helps explain them when you choose to allow it. Rules-only replies remain available when AI explanations are off or a provider is unavailable.'},
  {title:'Does Advisor invest or file taxes for me?',body:'No. Advisor does not move money, execute trades or file tax returns. Tax and allocation workflows retain their existing review restrictions. Card matches remain withheld until their value calculations are validated.'},
];
export function Landing() {
  const [sampleStage,setSampleStage] = useState(0);
  const look = selectedLook();
  const theme = useSyncExternalStore(subscribeTheme, currentTheme, currentTheme);
  return <MotionWorld><div className="lp lp-v3 l5-landing" data-look={look} data-scheme={theme}>
    <LandingHeader/>
    <CinematicHero look={look} explore={()=>jump('l3-sample')} notice={()=>jump('l3-data-notice')}/>
    <FinanceOrbit explore={()=>{setSampleStage(0);jump('l3-sample');}}/>
    <section className="l5-proof" aria-labelledby="l5-proof-title"><div className="l3-container"><div className="l5-proof-heading"><h2 id="l5-proof-title">The picture behind<br/>the numbers</h2><p>One fictional month, fully accounted for. Follow the deductions and inspect what remains.</p></div><HeroScene/></div></section>
    <FinanceFeatures explore={(stage=0)=>{setSampleStage(stage);jump('l3-sample');}} reserve={()=>jump('l3-reserve-title')}/>
    <SampleJourney active={sampleStage} setActive={setSampleStage}/>
    <ReserveLab/>
    <section className="l3-section l3-control-section" aria-labelledby="l3-control">
      <div className="l3-container l3-control-layout">
        <div>
          <h2 id="l3-control" tabIndex={-1}>Know the pilot<br/><span>before you begin</span></h2>
          <div className="l3-data-notice" aria-labelledby="l3-data-notice">
            <h3 id="l3-data-notice" tabIndex={-1}>Pilot data notice</h3>
            <p>This is a test prototype. Approved privacy and service terms are not published yet. Use fictional figures only; do not enter real financial or identity information.</p>
            <p>You can explore this sample without an account. It uses fictional data and does not save a plan.</p>
          </div>
        </div>
        <div className="l3-faq" id="l3-help">
          {questions.map(q=><details key={q.title}><summary>{q.title}<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden="true"><path d="M3 10h14m-7-7v14"/></svg></summary><p>{q.body}</p></details>)}
          <p className="l3-faq-note">Educational examples, not licensed investment, tax or credit advice. No promised returns.</p>
        </div>
      </div>
    </section>
    <footer className="l3-footer">
      <div className="l3-container">
        <div className="l3-close">
          <div><h2>Try your next month<br/>with fictional figures</h2><p>Create a test profile, enter monthly figures manually, and review your spending and planning results. Privacy and service terms are pending; this pilot is not ready for real financial data.</p></div>
          <a className="l3-button" href="#/signup">Create pilot account<span><Arrow diagonal/></span></a>
        </div>
        <div className="l3-footer-row">
          <a className="l3-brand" href="#/" aria-label="Advisor home"><Mark/><span>Advisor</span></a>
          <nav aria-label="Pilot information">
            <a href="#main" onClick={e=>{e.preventDefault();jump('l3-data-notice');}}>Pilot data notice</a>
            <a href="#main" onClick={e=>{e.preventDefault();jump('l3-control');}}>Pilot help & limits</a>
            <a href="#/privacy">Privacy Policy</a>
            <a href="#/terms">Terms of Service</a>
            <a href="#/login">Log in<Arrow/></a>
          </nav>
        </div>
      </div>
    </footer>
  </div></MotionWorld>;
}

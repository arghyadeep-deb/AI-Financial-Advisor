import { useEffect, useRef, useState, type ReactNode } from 'react';
import { LANDING_SCENARIO as sample, money } from './storyScenario';
import { useLandingReducedMotion } from './LandingMotion';
import './showcase.css';

function StoryPanel({ children, className = '' }: {children:ReactNode;className?:string}) {
  const ref = useRef<HTMLDivElement>(null);
  const [seen, setSeen] = useState(false);
  const reduced = useLandingReducedMotion();
  useEffect(() => {
    const element = ref.current;
    if (!element || reduced) return;
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {setSeen(true); observer.disconnect();}
    }, {threshold:.2});
    observer.observe(element);
    return () => observer.disconnect();
  }, [reduced]);
  return <div ref={ref} className={'l4-story-panel ' + className} data-drawn={seen && !reduced ? 'true' : undefined}>{children}</div>;
}

export function MonthFlow() {
  return <div className="l4-month-flow">
    <div className="l4-flow-heading"><span>One fictional month</span><span>January</span></div>
    <h3>Follow the money</h3>
    <svg className="l4-flow-diagram" viewBox="0 0 440 268" role="img" aria-label="80,000 income less 35,000 spending, 5,000 debt, 7,500 emergency savings and 3,250 buffer leaves 29,250">
      <g className="l4-flow-grid"><path d="M0 48h440M0 108h440M0 168h440M0 228h440M48 0v268M108 0v268M168 0v268M228 0v268M288 0v268M348 0v268M408 0v268"/></g>
      <g className="l4-flow-lines"><path d="M82 61h80q20 0 20 20v115q0 20 20 20h90"/><path d="M182 121h110M182 168h110"/><path className="l4-flow-result-line" d="M82 61h80q20 0 20 20v115q0 20 20 20h90"/></g>
      <g className="l4-flow-nodes"><rect x="12" y="30" width="128" height="62" rx="8"/><rect x="262" y="34" width="164" height="48" rx="8"/><rect x="262" y="98" width="164" height="48" rx="8"/><rect x="262" y="156" width="164" height="48" rx="8"/><rect className="l4-flow-result-node" x="262" y="214" width="164" height="48" rx="8"/></g>
      <path className="l4-flow-lines" d="M140 61h122"/>
      <g className="l4-flow-labels"><text x="28" y="53">Income</text><text className="l4-flow-value" x="28" y="76">₹80,000</text><text x="278" y="63">Spending · ₹35,000</text><text x="278" y="127">Debt · ₹5,000</text><text x="278" y="185">Savings + buffer · ₹10,750</text><text className="l4-flow-final" x="278" y="244">Remaining · ₹29,250</text></g>
    </svg>
    <p>Each deduction has a place.<br/>Every result has a source.</p>
  </div>;
}

function SourceVisual() {
  return <StoryPanel className="l4-source-visual">
    <div className="l4-mini-header"><span>January · source ledger</span><span>Selected entries</span></div>
    <div className="l4-source-list">{sample.entries.slice(0,4).map(entry => <div key={entry.id}><span className="l4-row-reference">{entry.id}</span><span>{entry.label}</span><strong>{money(entry.amount)}</strong></div>)}</div>
    <div className="l4-source-transfer"><span>TRF-1</span><span>Own-account transfer</span><strong>Excluded</strong></div>
    <div className="l4-source-link"><span>Source entries</span><svg viewBox="0 0 160 24" aria-hidden="true"><path className="l4-draw" d="M4 12h146m-8-6 8 6-8 6"/></svg><span>Monthly report</span></div>
  </StoryPanel>;
}

function SpendingVisual() {
  const rows = sample.entries.filter(entry => entry.kind === 'expense');
  return <StoryPanel className="l4-spending-visual">
    <div className="l4-mini-header"><span>Everyday spending</span><span>4 categories</span></div>
    <div className="l4-visual-total">{money(sample.expenses)}</div>
    {rows.map((entry,i) => <div className="l4-expense" key={entry.id}><div><span>{entry.label}</span><span>{money(String(-BigInt(entry.amount)))}</span></div><svg viewBox="0 0 400 8" preserveAspectRatio="none" aria-hidden="true"><path d="M0 4h400"/><path className={'l4-draw l4-bar-'+i} d={'M0 4h'+Number(-BigInt(entry.amount))/1500000*400}/></svg></div>)}
  </StoryPanel>;
}

function ReserveVisual() {
  return <StoryPanel className="l4-reserve-visual">
    <div className="l4-mini-header"><span>Emergency savings</span><span>Fictional example</span></div>
    <div className="l4-reserve-figures"><div><span>Saved</span><strong>{money(sample.savings)}</strong></div><div><span>Target</span><strong>{money(sample.target)}</strong></div></div>
    <svg className="l4-reserve-chart" viewBox="0 0 440 142" role="img" aria-label="120,000 saved toward a 210,000 target, leaving a 90,000 gap">
      <path className="l4-reserve-baseline" d="M16 100h408M16 24v88M424 24v88"/>
      <path className="l4-reserve-path l4-draw" d="M16 100h233.14"/>
      <path className="l4-reserve-gap" d="M249.14 100h174.86"/>
      <path className="l4-reserve-baseline" d="M249.14 84v30"/>
      <text x="16" y="136">Saved so far</text><text x="424" y="136" textAnchor="end">Six months of expenses</text>
    </svg>
    <div className="l4-gap-note"><span>Gap to explore</span><strong>{money(sample.gap)}</strong></div>
  </StoryPanel>;
}

function ExplanationVisual() {
  return <StoryPanel className="l4-explanation-visual">
    <div className="l4-mini-header"><span>Calculation first</span><span>Explanation second</span></div>
    <div className="l4-equation"><span>₹40,000<small>Before reserves</small></span><span aria-hidden="true">−</span><span>₹7,500<small>Emergency savings</small></span><span aria-hidden="true">−</span><span>₹3,250<small>Cash buffer</small></span></div>
    <div className="l4-explanation-result"><span>Left in this example</span><strong>₹29,250</strong></div>
    <div className="l4-explanation-copy"><span>Sample explanation</span><p>After everyday spending and debt, this month leaves ₹40,000. Setting aside emergency savings and a cash buffer leaves ₹29,250.</p></div>
  </StoryPanel>;
}

function Explore({children,onClick}:{children:ReactNode;onClick:()=>void}) {
  return <button className="l4-explore" type="button" onClick={onClick}>{children}<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d="M4 12h15m-6-6 6 6-6 6"/></svg></button>;
}

export function FinanceFeatures({explore,reserve}:{explore:(stage?:number)=>void;reserve:()=>void}) {
  return <section className="l4-features l3-section" aria-labelledby="l4-features-title"><div className="l3-container">
    <div className="l4-feature-heading"><h2 id="l4-features-title">Less guesswork.<br/>More understanding.</h2><p>Start with the figures. See what they mean.<br/>Make room for the month ahead.</p></div>
    <div className="l4-feature-grid">
      <article className="l4-feature l4-feature-wide"><SourceVisual/><div className="l4-feature-copy"><h3>A month you can trace</h3><p>Follow a fictional ledger from individual entries to its monthly report. Spending, debt and transfers each keep their own place.</p><ul><li>Source references stay beside each entry</li><li>Own-account transfers stay out of spending</li><li>One example connects every view</li></ul><Explore onClick={()=>explore(0)}>Explore the sample month</Explore></div></article>
      <article className="l4-feature"><SpendingVisual/><div className="l4-feature-copy"><h3>See where spending goes</h3><p>Read the categories behind the total. The sample separates everyday expenses from debt payments.</p><Explore onClick={()=>explore(1)}>Inspect the spending</Explore></div></article>
      <article className="l4-feature"><ReserveVisual/><div className="l4-feature-copy"><h3>Make space for emergencies</h3><p>Explore the savings gap and choose a timeline. See how it changes the amount left each month.</p><Explore onClick={reserve}>Try the savings calculator</Explore></div></article>
      <article className="l4-feature l4-feature-wide l4-feature-mirrored"><ExplanationVisual/><div className="l4-feature-copy"><h3>Understand the number</h3><p>Fixed rules calculate the figures. Optional AI can explain them when you allow it. The explanation follows the calculation.</p><ul><li>Inspect the assumptions and deductions</li><li>Keep using rules-only explanations</li><li>Explore without an account</li></ul><Explore onClick={()=>explore(2)}>Follow the calculation</Explore></div></article>
    </div>
  </div></section>;
}

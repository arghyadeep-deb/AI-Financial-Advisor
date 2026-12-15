import { useEffect, useRef, useState, type RefObject } from "react";
import { StatementScreen, CheckedTransactionsScreen, MonthlyReportScreen, BudgetGoalScreen } from "./StoryScreens";
import type { LandingScenario } from "./storyScenario";

const STEPS = [
  { id: "upload", title: "Preview a sample statement", body: "Follow seven fictional entries through January. Each entry keeps its source row in this sample upload preview." },
  { id: "check", title: "Check each entry", body: "Compare each entry with its source before it counts. The balance check shows whether the confirmed entries reconcile to the closing balance." },
  { id: "report", title: "Read the sample report", body: "Separate spending from debt and transfers. Follow the amount left before reserves through to the estimate after the top-up and buffer." },
  { id: "plan", title: "Plan from the reserve gap", body: "See how declared savings shape the reserve top-up. This sample plan leaves the budget limit, goal date and funding account open." },
];

/**
 * Scroll story: the copy scrolls on the left, and the matching product screen stays pinned on the right.
 * The pinned column lives inside the same grid cell as the copy, so it can never sit over other sections.
 */
export function LandingStory({ scenario, start }: { scenario: LandingScenario; start: RefObject<HTMLHeadingElement> }) {
  const [active, setActive] = useState(0);
  const steps = useRef<(HTMLElement | null)[]>([]);
  useEffect(() => {
    // The active step is the last one whose top has passed the middle of the viewport.
    let frame = 0;
    const update = () => {
      frame = 0;
      let index = 0;
      steps.current.forEach((el, i) => { if (el && el.getBoundingClientRect().top < window.innerHeight * 0.5) index = i; });
      setActive(index);
    };
    const schedule = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    return () => { window.removeEventListener("scroll", schedule); window.removeEventListener("resize", schedule); cancelAnimationFrame(frame); };
  }, []);
  // Pinned (desktop) copy is decorative: no focusable controls inside the aria-hidden stage.
  const pinned = [
    <StatementScreen key="s" scenario={scenario}/>,
    <CheckedTransactionsScreen key="c" scenario={scenario}/>,
    <MonthlyReportScreen key="r" scenario={scenario}/>,
    <BudgetGoalScreen key="p" scenario={scenario}/>,
  ];
  // Inline copy pairs each step with its screen for phones and reduced motion (reading order is preserved).
  const inline = [
    <StatementScreen key="s" scenario={scenario}/>,
    <CheckedTransactionsScreen key="c" scenario={scenario}/>,
    <MonthlyReportScreen key="r" scenario={scenario}/>,
    <BudgetGoalScreen key="p" scenario={scenario}/>,
  ];
  return <section className="lp-band lp-story" aria-label="How one month moves through the product">
    <div className="lp-wrap lp-story-grid">
      <div className="lp-story-steps">
        {STEPS.map((s, i) => (
          <article key={s.id} data-step={i} ref={(el) => { steps.current[i] = el; }} className={"lp-story-step" + (i === active ? " is-on" : "")}>
            <p className="lp-kicker">{String(i + 1).padStart(2, "0")} · {s.id}</p>
            <h2 ref={i === 0 ? start : undefined} tabIndex={-1}>{s.title}</h2>
            <p className="lp-lead">{s.body}</p>
            <div className="lp-story-inline">{inline[i]}</div>
          </article>
        ))}
      </div>
      {/* Decorative mirror of the paired screens: aria-hidden and inert, so nothing inside it can take focus. */}
      <div className="lp-story-stage" aria-hidden="true" {...{ inert: "" }}>
        <div className="lp-stage-panel" key={active}>{pinned[active]}</div>
        <p className="lp-stage-count">Step {active + 1} of {STEPS.length} · fictional example</p>
      </div>
    </div>
  </section>;
}

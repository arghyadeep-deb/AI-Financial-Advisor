import { useEffect, useState, type ReactNode } from "react";
import { Icon, Spinner } from "./Icons";

const WIDTHS = [10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100];

/** A placeholder bar. Static, or a gentle opacity pulse (never a shimmer). Hide from assistive tech and put aria-busy on the region. */
export function Skeleton({ w = 60, h = "text", pulse = true, className }: { w?: number; h?: "text" | "title" | "figure"; pulse?: boolean; className?: string }) {
  const step = WIDTHS.reduce((a, b) => (Math.abs(b - w) < Math.abs(a - w) ? b : a), 60);
  return <span className={"ui-skel ui-skel-" + h + " ui-skel-w" + step + (pulse ? " ui-skel-pulse" : "") + (className ? " " + className : "")} aria-hidden="true" />;
}

/** Skeleton rows that hold the layout while data loads: label bar on the left, a short value bar on the right. */
export function SkeletonRows({ rows = 3, pulse = true }: { rows?: number; pulse?: boolean }) {
  const widths = [45, 60, 38, 52, 44];
  return (
    <div className="ui-skel-rows" aria-hidden="true">
      {Array.from({ length: rows }, (_, i) => (
        <div className="ui-skel-row" key={i}><Skeleton w={widths[i % widths.length]} pulse={pulse} /><Skeleton w={15} pulse={pulse} className="ui-skel-end" /></div>
      ))}
    </div>
  );
}

export const ANALYSIS_STEPS = ["Checking income", "Emergency fund", "Split", "Projection"];

/** Moves a step index forward on a timer while `running` is true and parks on the last step (it never claims "done" by itself). */
export function useStepProgress(running: boolean, count = ANALYSIS_STEPS.length, everyMs = 7000): number {
  const [i, setI] = useState(0);
  useEffect(() => {
    if (!running) { setI(0); return; }
    const t = window.setInterval(() => setI((n) => Math.min(n + 1, count - 1)), everyMs);
    return () => window.clearInterval(t);
  }, [running, count, everyMs]);
  return i;
}

export type LoadingStepsProps = {
  /** Step names. Default: the four analysis steps. */
  steps?: string[];
  /** Index of the step in progress (0-based). Use steps.length when all are done. */
  current: number;
  title?: ReactNode;
  /** Extra sentence after "Step 3 of 4." in the live region. */
  note?: ReactNode;
  className?: string;
};

/** The 4-step analysis progress. Text carries the state; the spinner is decoration and stands still under reduced motion. */
export function LoadingSteps({ steps = ANALYSIS_STEPS, current, title = "Working through your numbers", note = "This takes up to 45 seconds. Rules do the maths first. The AI only explains it afterwards.", className }: LoadingStepsProps) {
  const at = Math.min(current + 1, steps.length);
  return (
    <div className={"ui-steps" + (className ? " " + className : "")}>
      <h3 className="ui-steps-title">{title}</h3>
      <p className="ui-steps-note" role="status">Step {at} of {steps.length}. {note}</p>
      <ol className="ui-steps-list">
        {steps.map((s, i) => {
          const state = i < current ? "done" : i === current ? "active" : "pending";
          return (
            <li key={s} className={"ui-step ui-step-" + state}>
              <span className="ui-step-mark" aria-hidden="true">
                {state === "done" ? <Icon name="check" size={20} /> : state === "active" ? <Spinner size={20} /> : <span className="ui-step-ring" />}
              </span>
              <span>{s}</span>
              <span className="ui-step-state">{state === "done" ? "Done" : state === "active" ? "Working" : "Waiting"}</span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

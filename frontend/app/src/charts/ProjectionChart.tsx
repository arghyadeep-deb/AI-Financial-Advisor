import type { ReactNode } from "react";
import { compactInr } from "../format";
import { useWidth } from "./useWidth";

export type ProjectionPoint = { year: number; value: number };

export type ProjectionChartProps = {
  /** The plan series (the one accent line). Years from today, rupees: [{year:5,value:3700000}, …]. */
  plan: ProjectionPoint[];
  /** The "if nothing changes" series, drawn dashed. */
  current?: ProjectionPoint[];
  /** Balance today, drawn as the start of both lines (default 0). */
  start?: number;
  planLabel?: string;
  currentLabel?: string;
  /** Under the chart, e.g. "projection, not a promise · assumes 12% a year". */
  caption?: ReactNode;
  /** Replace the generated text alternative. */
  ariaLabel?: string;
  className?: string;
};

const niceStep = (raw: number) => {
  const mag = Math.pow(10, Math.floor(Math.log10(raw || 1)));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * mag >= raw) return m * mag;
  return 10 * mag;
};

/** Projected balance over time. Plan = solid accent line, current = dashed grey. Direct labels, y axis in L / Cr, draws in over 600 ms. */
export function ProjectionChart({ plan, current = [], start = 0, planLabel = "With this plan", currentLabel = "Current path", caption, ariaLabel, className }: ProjectionChartProps) {
  const [ref, w] = useWidth();
  const narrow = w < 480;
  const H = narrow ? 256 : 296;
  const padL = narrow ? 56 : 62, padR = narrow ? 14 : 112, padT = 20, padB = 34;
  const all = [...plan, ...current];
  const xMax = Math.max(1, ...all.map((p) => p.year));
  const vMax = Math.max(1, start, ...all.map((p) => p.value));
  const step = niceStep(vMax / 4);
  const yMax = step * 4;
  const plotW = w - padL - padR, plotH = H - padT - padB;
  const X = (yr: number) => padL + (yr / xMax) * plotW;
  const Y = (v: number) => padT + (1 - v / yMax) * plotH;
  const r1 = (n: number) => Math.round(n * 10) / 10;
  const line = (pts: ProjectionPoint[]) => [[0, start], ...pts.map((p) => [p.year, p.value])].map(([yr, v]) => `${r1(X(yr))},${r1(Y(v))}`).join(" ");
  const years = Array.from(new Set(all.map((p) => p.year))).sort((a, b) => a - b);
  const lastPlan = plan[plan.length - 1], lastCur = current[current.length - 1];
  const sig = plan.map((p) => p.value).join(",") + "|" + current.map((p) => p.value).join(",") + "|" + w;

  const text = ariaLabel ?? "Projected balance. " + planLabel + ": " + plan.map((p) => `${compactInr(p.value)} at ${p.year} years`).join(", ") +
    (current.length ? ". " + currentLabel + ": " + current.map((p) => `${compactInr(p.value)} at ${p.year} years`).join(", ") : "") + ".";

  // Keep the two end labels apart if the lines finish close together.
  const endGap = lastPlan && lastCur ? Math.abs(Y(lastPlan.value) - Y(lastCur.value)) : 99;
  const curShift = endGap < 40 ? 40 - endGap : 0;

  return (
    <figure className={"ch-fig" + (className ? " " + className : "")}>
      <div className="ch-box" ref={ref}>
        <svg key={sig} className="ch-svg ch-proj" width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={text}>
          {[0, 1, 2, 3, 4].map((i) => {
            const v = step * i, y = r1(Y(v));
            return (
              <g key={i}>
                <line x1={padL} x2={w - padR} y1={y} y2={y} className={i === 0 ? "ch-axis-line" : "ch-grid"} />
                <text x={padL - 8} y={y + 4} textAnchor="end" className="ch-t ch-t-muted">{compactInr(v)}</text>
              </g>
            );
          })}
          {[0, ...years].map((yr) => (
            <text key={yr} x={r1(X(yr))} y={H - 10} textAnchor={yr === xMax && narrow ? "end" : "middle"} className="ch-t ch-t-muted">{yr === 0 ? "Today" : yr + " yr"}</text>
          ))}
          {current.length ? <polyline points={line(current)} className="ch-cur" fill="none" strokeDasharray="6 5" /> : null}
          <polyline points={line(plan)} className="ch-plan" fill="none" pathLength={1} />
          <g className="ch-late">
            {current.map((p) => <circle key={"c" + p.year} cx={r1(X(p.year))} cy={r1(Y(p.value))} r={3.5} className="ch-dot ch-dot-cur" />)}
            {plan.map((p) => <circle key={"p" + p.year} cx={r1(X(p.year))} cy={r1(Y(p.value))} r={4} className="ch-dot ch-dot-plan" />)}
            {plan.map((p, i) => {
              const last = i === plan.length - 1;
              if (last && !narrow) return null;
              return <text key={"pl" + p.year} x={r1(X(p.year))} y={r1(Y(p.value)) - 11} textAnchor={last ? "end" : "middle"} className="ch-t ch-t-strong">{compactInr(p.value)}</text>;
            })}
            {current.map((p, i) => {
              const last = i === current.length - 1;
              if (last && !narrow) return null;
              return <text key={"cl" + p.year} x={r1(X(p.year))} y={r1(Y(p.value)) + 21} textAnchor={last ? "end" : "middle"} className="ch-t ch-t-soft">{compactInr(p.value)}</text>;
            })}
            {!narrow && lastPlan ? (
              <g>
                <text x={r1(X(lastPlan.year)) + 12} y={r1(Y(lastPlan.value)) + 1} className="ch-t ch-t-end">{compactInr(lastPlan.value)}</text>
                <text x={r1(X(lastPlan.year)) + 12} y={r1(Y(lastPlan.value)) + 18} className="ch-t ch-t-plan">{planLabel}</text>
              </g>
            ) : null}
            {!narrow && lastCur ? (
              <g>
                <text x={r1(X(lastCur.year)) + 12} y={r1(Y(lastCur.value)) + 1 + curShift} className="ch-t ch-t-end ch-t-soft">{compactInr(lastCur.value)}</text>
                <text x={r1(X(lastCur.year)) + 12} y={r1(Y(lastCur.value)) + 18 + curShift} className="ch-t ch-t-soft">{currentLabel}</text>
              </g>
            ) : null}
          </g>
        </svg>
      </div>
      {narrow ? (
        <ul className="ch-key">
          <li><svg width="22" height="8" aria-hidden="true"><line x1="0" x2="22" y1="4" y2="4" className="ch-key-plan" /></svg>{planLabel}</li>
          {current.length ? <li><svg width="22" height="8" aria-hidden="true"><line x1="0" x2="22" y1="4" y2="4" className="ch-key-cur" strokeDasharray="5 4" /></svg>{currentLabel}</li> : null}
        </ul>
      ) : null}
      {caption ? <figcaption className="ch-caption">{caption}</figcaption> : null}
    </figure>
  );
}

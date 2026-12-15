/** Authoritative bands: mirror engines/financial_health_engine.py _get_grade (A+ 90, A 80, B+ 70, B 60, C 50, D below 50). */
export const SCORE_BANDS = [
  { grade: "D", from: 0, to: 49 },
  { grade: "C", from: 50, to: 59 },
  { grade: "B", from: 60, to: 69 },
  { grade: "B+", from: 70, to: 79 },
  { grade: "A", from: 80, to: 89 },
  { grade: "A+", from: 90, to: 100 },
] as const;

/** Grade for a 0–100 score using the bands drawn here. Use the backend's grade when it sends one. */
export function gradeFor(score: number): string {
  const band = [...SCORE_BANDS].reverse().find((b) => score >= b.from);
  return (band ?? SCORE_BANDS[0]).grade;
}

export type ScoreScaleProps = {
  /** 0–100, or null when the score is unknown (the scale is drawn without a marker). */
  score: number | null;
  /** Grade as sent by the backend. Falls back to the band for the score. */
  grade?: string | null;
  className?: string;
};

/** The 0–100 scale: six bands (D under 50, C 50–59, B 60–69, B+ 70–79, A 80–89, A+ 90 and above), a marker with "79 · B+", boundary numbers. */
export function ScoreScale({ score, grade, className }: ScoreScaleProps) {
  const known = typeof score === "number" && Number.isFinite(score);
  const s = known ? Math.max(0, Math.min(100, score as number)) : 0;
  const g = known ? (grade || gradeFor(s)) : null;
  const anchor = s > 90 ? "end" : s < 10 ? "start" : "middle";
  const label = known
    ? `Health score ${Math.round(s)} of 100, grade ${g}. Bands: D under 50, C 50 to 59, B 60 to 69, B plus 70 to 79, A 80 to 89, A plus 90 and above.`
    : "Health score not available. Bands: D under 50, C 50 to 59, B 60 to 69, B plus 70 to 79, A 80 to 89, A plus 90 and above.";
  return (
    <div className="ch-scale-box">
    <svg className={"ch-svg ch-scale" + (className ? " " + className : "")} width="100%" height="112" role="img" aria-label={label}>
      {SCORE_BANDS.map((b) => {
        const next = b.grade === "A" ? 100 : b.to + 1;
        const w = next - b.from;
        const fill = known ? Math.max(0, Math.min(1, (s - b.from) / w)) * w : 0;
        return (
          <g key={b.grade}>
            <rect x={b.from + "%"} y="48" width={w + "%"} height="12" className="ch-track ch-band" />
            {fill > 0 ? <rect x={b.from + "%"} y="48" width={fill + "%"} height="12" className="ch-band-fill ch-grow" /> : null}
            <text x={b.from + w / 2 + "%"} y="79" textAnchor="middle" className={"ch-t " + (b.grade === g ? "ch-t-ink" : "ch-t-muted")}>{b.grade}</text>
          </g>
        );
      })}
      {[[0, "0", "start"], [50, "50", "middle"], [60, "60", "middle"], [70, "70", "middle"], [80, "80", "middle"], [90, "90", "middle"], [100, "100", "end"]].map(([at, t, a]) => (
        <text key={String(t)} x={at + "%"} y="102" textAnchor={a as "start" | "middle" | "end"} className={"ch-t ch-t-muted" + (at === 100 ? " ch-hide-narrow" : "") + (at === 90 ? " ch-t-90" : "")}>{t}</text>
      ))}
      {known ? (
        <g>
          <text x={s + "%"} y="22" textAnchor={anchor} className="ch-t ch-score">{Math.round(s)} · {g}</text>
          <rect x={s + "%"} y="30" width="2" height="30" className="ch-tick" transform="translate(-1 0)" />
        </g>
      ) : null}
    </svg>
    </div>
  );
}

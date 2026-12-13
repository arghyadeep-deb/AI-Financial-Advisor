/** Plain words for the one credit score the Credit page shows. The server decides which score and source
 *  (backend/services/credit.py shown_score); this file only turns that into sentences. No React, so it can be unit-tested. */

/** A band on the usual Indian 300 to 900 range. Same table as engines/credit_bands.py (a Python test checks both). */
export type Band = { key: "very_low" | "low" | "fair" | "good"; label: string; min: number; max: number; range?: string };

export const CREDIT_SCALE_MIN = 300;
export const CREDIT_SCALE_MAX = 900;
export const CREDIT_GOOD_FROM = 750;
export const CREDIT_STALE_DAYS = 90;
export const CREDIT_BANDS: Band[] = [
  { key: "very_low", label: "Very low", min: 300, max: 549 },
  { key: "low", label: "Low", min: 550, max: 649 },
  { key: "fair", label: "Fair", min: 650, max: 749 },
  { key: "good", label: "Good", min: 750, max: 900 },
];

/** The band for a whole score from 300 to 900, or null (no score, or a number outside that range). */
export function bandFor(score: number | null | undefined): Band | null {
  if (typeof score !== "number" || !Number.isInteger(score)) return null;
  const b = CREDIT_BANDS.find((x) => score >= x.min && score <= x.max);
  return b ? { ...b, range: `${b.min} to ${b.max}` } : null;
}

export type ShownScore = {
  score: number | null;
  source: "manual" | "profile" | null;
  as_of: string | null;
  entered_on: string | null;
  bureau_label: string | null;
  status: "unknown" | "current" | "stale" | "undated";
  age_days?: number | null;
  stale_after_days?: number;
  band?: Band | null;
  good_from?: number;
  counts_for_health: boolean;
  health_points: number | null;
  health_points_max: number;
  profile_score: number | null;
  scale_min: number | null;
  scale_max: number | null;
  mismatch: boolean;
  other_entry: { score: number | null; as_of: string | null; bureau_label: string | null } | null;
};

type Fmt = (iso: string) => string;

/** The rule Advisor's health score uses for the credit part. Same thresholds as engines/financial_health_engine.py. */
export const HEALTH_POINT_BANDS: [string, number][] = [
  ["800 or more", 10], ["750 to 799", 8], ["700 to 749", 6], ["650 to 699", 4], ["Below 650", 2],
];

/** Where the shown score came from, and its date. */
export function sourceLine(s: ShownScore, fmt: Fmt): string {
  if (s.score === null) return "";
  if (s.source === "manual") {
    const typed = s.entered_on ? `You typed this on ${fmt(s.entered_on)}.` : "You typed this here.";
    const dated = s.as_of ? ` Score date: ${fmt(s.as_of)}` + (s.bureau_label ? `, from ${s.bureau_label}.` : ".") : "";
    const scale = s.scale_min !== null && s.scale_max !== null && (s.scale_min !== 300 || s.scale_max !== 900)
      ? ` On a ${s.scale_min} to ${s.scale_max} scale.` : "";
    return typed + dated + scale;
  }
  return "From your profile. No date is recorded for this score.";
}

/** Words for the status dot. */
export function statusWord(s: ShownScore): string {
  return s.status === "stale" ? "Out of date" : s.status === "current" ? "Current" : s.status === "undated" ? "No date yet" : "Unknown";
}

/** How the shown score feeds Advisor's health score. */
export function healthLine(s: ShownScore): string {
  if (s.score === null) {
    return `With no score on your profile, Advisor's health score leaves out the credit part (${s.health_points_max} points) and works from the other parts.`;
  }
  if (s.counts_for_health && s.health_points !== null) {
    return `Advisor's health score uses this score: ${s.score} earns ${s.health_points} of ${s.health_points_max} credit points.`;
  }
  return `Your profile does not have this score, so Advisor's health score leaves out the credit part (${s.health_points_max} points) for now.`;
}

/** The note when the profile and the newest dated entry disagree. Empty when they agree. */
export function mismatchLine(s: ShownScore, fmt: Fmt): string {
  if (!s.mismatch || !s.other_entry) return "";
  const when = s.other_entry.as_of ? ` (dated ${fmt(s.other_entry.as_of)})` : "";
  const said = s.other_entry.score === null ? "says you don't know your score" : `says ${s.other_entry.score}`;
  return `Your profile says ${s.profile_score}, but your latest entry here${when} ${said}. Advisor's health score uses the profile one. Update whichever is out of date.`;
}

/** The band in plain words, or "" when the score is on another scale (no 300 to 900 band then). */
export function bandLine(s: ShownScore): string {
  if (s.score === null) return "";
  const b = s.band ?? (s.scale_min === null || (s.scale_min === CREDIT_SCALE_MIN && s.scale_max === CREDIT_SCALE_MAX) ? bandFor(s.score) : null);
  if (!b) return "This score is on another scale, so Advisor does not place it in a 300 to 900 band.";
  const good = b.key === "good" ? "" : ` ${CREDIT_GOOD_FROM} or more is generally seen as good in India.`;
  return `Band: ${b.label} (${b.min} to ${b.max}) on the usual 300 to 900 range.${good}`;
}

/** How fresh the number is, and when to update it. Never claims anything about the real score today. */
export function freshnessLine(s: ShownScore, fmt: Fmt): string {
  const days = s.stale_after_days ?? CREDIT_STALE_DAYS;
  if (s.score === null) return "";
  if (s.status === "stale" && s.as_of) {
    return `This score is dated ${fmt(s.as_of)}, more than ${days} days ago, so it may have changed. Add a newer one when you next check your report.`;
  }
  if (s.status === "undated") return `Add a dated entry below so Advisor can tell you when this score is more than ${days} days old.`;
  return `Scores change as lenders report your repayments. Update it here every 3 months, or when you see a new report. After ${days} days Advisor marks it out of date.`;
}

/** What the credit row on Health and the Dashboard shows: the same band and the 750 "good" line, not 800. */
export function healthRowText(score: number | null): { value: string; benchmark: string; target: number } | null {
  const b = bandFor(score);
  if (score === null || !b) return null;
  return { value: `${score}, ${b.label} band`, benchmark: `${CREDIT_GOOD_FROM}+, the Good band`, target: CREDIT_GOOD_FROM };
}

/** The monthly card spend to send back when the Credit page saves a score onto the profile: the saved figure
 *  as it is, and null (unknown) when none is saved. Never 0, which would turn "not known" into "no spend". */
export function profileCreditSpend(p: { monthly_credit_spend_paise?: unknown; monthly_credit_spend?: unknown } | null | undefined): string | null {
  const paise = p?.monthly_credit_spend_paise;
  if (typeof paise === "number" && Number.isInteger(paise) && paise >= 0) return (paise / 100).toFixed(2);
  const rupees = p?.monthly_credit_spend;
  if (typeof rupees === "number" && Number.isFinite(rupees) && rupees >= 0) return rupees.toFixed(2);
  return null;
}

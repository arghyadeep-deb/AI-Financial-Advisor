import { useEffect, useState } from "react";
import { api } from "../../lib";
import { formatDate, formatPaise } from "../../format";
import { Icon, StatusDot, type Status } from "../../ui";
import { Section } from "../money/common";

/** Goal tracking (pilot preview). The server works out every figure and every word of status;
 *  this only lays them out. Shown only while GET /capabilities/goal-tracking is not "disabled". */

export type TrackedGoal = {
  id: string; label: string; priority: number; target_date: string | null;
  status: "on_track" | "needs_more" | "date_passed" | "missing_details"; status_label: string; reason: string | null; note: string;
  saved_paise: number; target_paise: number | null; remaining_paise: number | null; months_left: number | null;
  required_monthly_paise: number | null; room_for_goal_paise: number | null; more_needed_monthly_paise: number | null;
  maths: string[];
};
export type Tracking = {
  state: "empty" | "data"; as_of: string; monthly_room_paise: number | null; combined_required_monthly_paise: number;
  combined_gap_monthly_paise: number | null; goals: TrackedGoal[]; notes: string[]; summary: string | null;
};

const TONE: Record<TrackedGoal["status"], Status> = { on_track: "ok", needs_more: "warn", date_passed: "bad", missing_details: "neutral" };
const money = (p: number | null | undefined) => formatPaise(p);

/** The headline figure and the line under it, for one goal. */
export function goalFigures(g: TrackedGoal): { fig: string; meta: string } {
  const by = g.target_date ? "by " + formatDate(g.target_date) : "no target date";
  if (g.status === "needs_more") return { fig: money(g.required_monthly_paise) + " a month needed", meta: "Gap " + money(g.more_needed_monthly_paise) + " a month · " + by };
  if (g.status === "on_track" && g.reason === "target_set_aside") return { fig: "₹0 a month needed", meta: "Target amount already set aside · " + by };
  if (g.status === "on_track") return { fig: money(g.required_monthly_paise) + " a month needed", meta: by };
  if (g.status === "date_passed") return { fig: money(g.remaining_paise) + " still to set aside", meta: "Target date was " + (g.target_date ? formatDate(g.target_date) : "not set") };
  if (g.required_monthly_paise !== null && g.required_monthly_paise !== undefined) return { fig: money(g.required_monthly_paise) + " a month needed", meta: "Safe-to-invest amount not checked yet · " + by };
  return { fig: g.target_paise ? money(g.target_paise) : "No target amount", meta: by };
}

export function GoalTrackingView({ data }: { data: Tracking }) {
  const room = data.monthly_room_paise;
  return (
    <Section id="pl-goal-tracking" title="Goal tracking (preview)" hint="Whether each saved goal is on track, and the monthly amount it needs by its target date. Worked out by fixed rules from your goals and your checked safe-to-invest amount, with no growth assumed." stack>
      {data.goals.length ? (
        <>
          {data.summary ? <p className="mn-note-2">{data.summary}</p> : null}
          <dl className="mn-facts">
            <div><dt>Estimated amount left each month</dt><dd>{room === null ? "Not checked yet" : money(room)}</dd></div>
            <div><dt>All goals together need each month</dt><dd>{money(data.combined_required_monthly_paise)}</dd></div>
            {data.combined_gap_monthly_paise ? <div><dt>Combined gap each month</dt><dd>{money(data.combined_gap_monthly_paise)}</dd></div> : null}
          </dl>
          <ul className="mn-list">
            {data.goals.map((g) => {
              const { fig, meta } = goalFigures(g);
              return (
                <li key={g.id}>
                  <details className="mn-disc">
                    <summary>
                      <span className="mn-disc-title">{g.label} <StatusDot status={TONE[g.status]}>{g.status_label}</StatusDot></span>
                      <span className="mn-disc-fig">{fig}</span>
                      <span className="mn-disc-meta">{meta}</span>
                      <Icon name="chevron" size={16} className="mn-disc-chev" />
                    </summary>
                    <div className="mn-disc-body mn-stack-sm">
                      <p className="mn-note-2">{g.note}</p>
                      {g.maths.length ? <ul className="mn-plain-list">{g.maths.map((m) => <li key={m}>{m}</li>)}</ul> : null}
                      <p className="mn-note">Priority {g.priority}.</p>
                    </div>
                  </details>
                </li>
              );
            })}
          </ul>
          <ul className="mn-plain-list">{data.notes.map((n) => <li key={n} className="mn-note">{n}</li>)}</ul>
        </>
      ) : <p className="mn-note">Add a goal with a target amount and a date to see whether it is on track.</p>}
    </Section>
  );
}

/** Loads the capability, then the tracking. Renders nothing while loading, when switched off, or on any error. */
export function GoalTracking({ refreshKey }: { refreshKey: string }) {
  const [data, setData] = useState<Tracking | null>(null);
  useEffect(() => {
    let live = true;
    void (async () => {
      const cap = await api("/capabilities/goal-tracking");
      if (!live) return;
      if (!cap.ok || !cap.data || cap.data.state === "disabled") { setData(null); return; }
      const r = await api("/goal-tracking");
      if (live) setData(r.ok && r.data && Array.isArray(r.data.goals) ? r.data : null);
    })();
    return () => { live = false; };
  }, [refreshKey]);
  return data ? <GoalTrackingView data={data} /> : null;
}

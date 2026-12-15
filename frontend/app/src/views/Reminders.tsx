import { useCallback, useEffect, useState } from "react";
import { api } from "../lib";
import { Banner, Button, Card, EmptyState, PageHeader, SkeletonRows } from "../ui";
import { NotificationPrefs } from "./reminders/NotificationPrefs";
import { failureBanner, isUnavailable } from "./household/common";
import { whenText } from "./settings/when";
import "./reminders/reminders.css";

type Notice = { id: string | number; category: string; message: string; created_at: string };
const CATEGORY: Record<string, string> = { report_ready: "Report ready", reminder: "Reminder" };
const DISMISSED_KEY = "advisor.dismissedNotices";

/** Dismissed notice ids are kept on this device, so a dismissed notice stays hidden after a reload. */
function readDismissed(): Set<string | number> {
  try { const v = JSON.parse(localStorage.getItem(DISMISSED_KEY) || "[]"); return new Set(Array.isArray(v) ? v : []); } catch { return new Set(); }
}
function saveDismissed(ids: Set<string | number>) {
  try { localStorage.setItem(DISMISSED_KEY, JSON.stringify([...ids].slice(-200))); } catch { /* storage full or blocked: keep it for this visit */ }
}

/** Reminders: the in-app notices, and the same notification controls Settings shows. */
export function Reminders() {
  const [notices, setNotices] = useState<Notice[] | null>(null);
  const [problem, setProblem] = useState<React.ReactNode>(null);
  const [dismissed, setDismissed] = useState<Set<string | number>>(() => readDismissed());
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    setRefreshing(true);
    const r = await api("/notifications");
    setRefreshing(false);
    if (!r.ok) { setProblem(isUnavailable(r) ? <Banner kind="info">Notices are not available yet.</Banner> : failureBanner(r)); setNotices([]); return; }
    setProblem(null);
    setNotices(Array.isArray(r.data) ? r.data : []);
  }, []);
  useEffect(() => { void load(); }, [load]);

  const shown = (notices ?? []).filter((n) => !dismissed.has(n.id));

  return (
    <>
      <PageHeader title="Reminders" subtitle="Notices appear here in the app. Email and push come later. Quiet hours use India time." />
      <div className="rem-grid">
        <Card title="In-app notices">
          {notices === null ? <div aria-busy="true"><SkeletonRows rows={3} /></div> : problem ? problem : shown.length === 0 ? (
            <EmptyState as="h3" framed={false} illustration="calendar" title="No notices to show.">
              <p>Reminders and report-ready notices will show up here.</p>
            </EmptyState>
          ) : (
            <ul className="rem-list">
              {shown.map((n) => (
                <li className="rem-item" key={n.id}>
                  <div>
                    <p className="rem-msg">{n.message}</p>
                    <p className="rem-meta">{CATEGORY[n.category] ?? n.category} · {whenText(n.created_at)}</p>
                  </div>
                  <Button size="sm" variant="ghost" aria-label={"Dismiss " + n.message} onClick={() => setDismissed((s) => { const next = new Set(s).add(n.id); saveDismissed(next); return next; })}>Dismiss</Button>
                </li>
              ))}
            </ul>
          )}
          <div className="rem-foot">
            <p>Dismiss hides a notice on this device. A new reminder still shows up.</p>
            <Button size="sm" loading={refreshing} loadingLabel="Refreshing…" onClick={() => void load()}>Refresh notices</Button>
          </div>
        </Card>
        <Card title="Preferences"><NotificationPrefs where="reminders" /></Card>
      </div>
    </>
  );
}

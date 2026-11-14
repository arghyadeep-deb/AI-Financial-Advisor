import { useEffect, useState, type FormEvent } from "react";
import { api } from "../../lib";
import { Banner, Button, Checkbox, Field, Select, SkeletonRows } from "../../ui";
import { failureBanner, isUnavailable } from "../household/common";

type Prefs = { enabled: boolean; categories: string[]; quiet_start: number | null; quiet_end: number | null };

const HOURS = [{ value: "", label: "Off" }, ...Array.from({ length: 24 }, (_, i) => ({ value: String(i), label: String(i).padStart(2, "0") + ":00" }))];

/** The one notification control set. Settings and Reminders both render it, so the two pages can never disagree.
 *  `where` only changes the button and confirmation wording that existing tests and users know. */
export function NotificationPrefs({ where }: { where: "settings" | "reminders" }) {
  const [state, setState] = useState<"loading" | "off" | "ready" | "error">("loading");
  const [errorText, setErrorText] = useState("");
  const [enabled, setEnabled] = useState(true);
  const [report, setReport] = useState(true);
  const [reminder, setReminder] = useState(true);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<React.ReactNode>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const r = await api("/preferences");
      if (!alive) return;
      if (!r.ok) { if (isUnavailable(r)) setState("off"); else { setErrorText(r.error ?? "Request failed."); setState("error"); } return; }
      const p: Prefs = r.data;
      setEnabled(!!p.enabled);
      setReport((p.categories || []).includes("report_ready"));
      setReminder((p.categories || []).includes("reminder"));
      setStart(p.quiet_start === null || p.quiet_start === undefined ? "" : String(p.quiet_start));
      setEnd(p.quiet_end === null || p.quiet_end === undefined ? "" : String(p.quiet_end));
      setState("ready");
    })();
    return () => { alive = false; };
  }, []);

  async function save(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    if ((start === "") !== (end === "") || (start !== "" && start === end)) {
      setNotice(<Banner kind="bad">Both quiet-hour boundaries are required and must differ (Asia/Kolkata).</Banner>);
      return;
    }
    setSaving(true);
    const categories = [report ? "report_ready" : null, reminder ? "reminder" : null].filter(Boolean);
    const r = await api("/preferences", { method: "PUT", body: { enabled, email_enabled: false, categories, quiet_start: start === "" ? null : Number(start), quiet_end: end === "" ? null : Number(end) } });
    setSaving(false);
    if (r.ok) setNotice(<Banner kind="ok">{where === "settings" ? "Saved." : "Reminder preferences saved. Email stays off."}</Banner>);
    else setNotice(failureBanner(r));
  }

  if (state === "loading") return <div aria-busy="true"><SkeletonRows rows={4} /></div>;
  if (state === "off") return <Banner kind="info">{where === "reminders" ? "Reminders are not available yet." : "Notification settings are not available yet."}</Banner>;
  if (state === "error") return <Banner kind="bad">{errorText}</Banner>;

  return (
    <form className="nprefs" onSubmit={save} noValidate>
      <Checkbox id="pref_on" label="Enable in-app notices" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
      <Checkbox label="Report ready" checked={report} onChange={(e) => setReport(e.target.checked)} />
      <Checkbox label="Planning reminders" checked={reminder} onChange={(e) => setReminder(e.target.checked)} />
      <div className="nprefs-hours">
        <Field label="Quiet hours start (India time)" id="pref_qs"><Select options={HOURS} value={start} onChange={(e) => setStart(e.target.value)} /></Field>
        <Field label="Quiet hours end (India time)" id="pref_qe"><Select options={HOURS} value={end} onChange={(e) => setEnd(e.target.value)} /></Field>
      </div>
      <p className="nprefs-note">In-app only. Email and push come later.</p>
      <div className="nprefs-msg" aria-live="polite">{notice}</div>
      <div><Button variant="primary" type="submit" loading={saving} loadingLabel="Saving…">{where === "settings" ? "Save notification settings" : "Save reminder preferences"}</Button></div>
    </form>
  );
}

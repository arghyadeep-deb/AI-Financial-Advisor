import { useEffect, useState, type FormEvent } from "react";
import { api } from "../../lib";
import { Banner, Button, Card, Field, Select, SkeletonRows, StatusDot } from "../../ui";
import { whenText, whenDate } from "./when";

type Doc = { document_id: string; start_date?: string | null; end_date?: string | null; created_at?: string | null };
/** A file's name in the list: its date range, or plain words when the dates were never read (not "? to ?"). */
function docLabel(j: Doc): string {
  if (j.start_date && j.end_date) return whenDate(j.start_date) + " to " + whenDate(j.end_date);
  if (j.start_date || j.end_date) return "Statement from " + whenDate((j.start_date || j.end_date)!);
  return "Statement" + (j.created_at ? " uploaded " + whenDate(String(j.created_at).slice(0, 10)) : "") + " (dates not read)";
}
type Look = { outcome: string; action: string; reason: string; at: string };
const HOURS = [{ value: "1", label: "1 hour" }, { value: "24", label: "1 day" }, { value: "72", label: "3 days" }];
const words = (s: string) => s.replace(/_/g, " ");

export function SupportCard() {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [log, setLog] = useState<Look[]>([]);
  const [pick, setPick] = useState("");
  const [hours, setHours] = useState("1");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<React.ReactNode>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const [imports, access] = await Promise.all([api("/statement-imports"), api("/support/access-log")]);
      if (!alive) return;
      const d: Doc[] = imports.ok && Array.isArray(imports.data) ? imports.data : [];
      setDocs(d);
      setPick(d[0]?.document_id ?? "");
      setLog(access.ok && Array.isArray(access.data) ? access.data : []);
    })();
    return () => { alive = false; };
  }, []);

  async function grant(e: FormEvent) {
    e.preventDefault();
    setNote(null); setBusy(true);
    const r = await api("/support/grants", { method: "POST", body: { document_id: pick, hours: Number(hours) } });
    setBusy(false);
    if (!r.ok) { setNote(<Banner kind="bad">{r.error}</Banner>); return; }
    const id = r.data.id;
    setNote(<>
      <Banner kind="ok">{"Support can open this one file until " + whenText(r.data.expires_at) + ". Each look is listed below."}</Banner>
      <div className="set-after"><Button onClick={async () => {
        const v = await api(`/support/grants/${id}/revoke`, { method: "POST" });
        setNote(v.ok ? <Banner kind="ok">Access stopped.</Banner> : <Banner kind="bad">{v.error}</Banner>);
      }}>Stop this access now</Button></div>
    </>);
  }

  const options = (docs ?? []).map((j) => ({ value: j.document_id, label: docLabel(j) }));

  return (
    <Card title="Support access">
      {docs === null ? <div aria-busy="true"><SkeletonRows rows={2} /></div> : (
        <div className="set-form">
          {docs.length === 0 ? (
            <p className="set-lead">Support can see technical details of a failed request (no money amounts) when you give them the request ID. They cannot open your files unless you allow it here for one file.</p>
          ) : (
            <>
              <p className="set-lead">Support cannot open your files unless you allow it here, for one file and a short time. Every look is recorded below.</p>
              <form className="set-form" onSubmit={grant} noValidate>
                <div className="set-two">
                  <Field label="File" id="sg_doc"><Select options={options} value={pick} onChange={(e) => setPick(e.target.value)} /></Field>
                  <Field label="Allow for" id="sg_hours"><Select options={HOURS} value={hours} onChange={(e) => setHours(e.target.value)} /></Field>
                </div>
                <div aria-live="polite">{note}</div>
                <div><Button type="submit" loading={busy} loadingLabel="Allowing…">Allow support to open this file</Button></div>
              </form>
            </>
          )}
          <h3 className="set-sub">Who looked</h3>
          {log.length === 0 ? <p className="set-lead">Support staff have not looked at anything of yours.</p> : (
            <ul className="set-log">
              {log.map((x, i) => (
                <li key={i}>
                  <StatusDot status={x.outcome === "allowed" ? "warn" : "neutral"}>{words(x.outcome)}</StatusDot>
                  <span>{" " + words(x.action) + ": " + x.reason}</span>
                  <span className="set-log-when">{whenText(x.at)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Card>
  );
}

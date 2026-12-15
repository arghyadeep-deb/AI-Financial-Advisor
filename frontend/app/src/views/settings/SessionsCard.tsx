import { useCallback, useEffect, useState } from "react";
import { api } from "../../lib";
import { Banner, Button, Card, SkeletonRows, Table } from "../../ui";
import { whenText } from "./when";

type Row = { id: string; created_at: string; expires_at: string; revoked_at: string | null; current: boolean };

export function SessionsCard() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [note, setNote] = useState<React.ReactNode>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    const r = await api("/sessions");
    if (!r.ok) { setProblem(r.error); setRows([]); return; }
    setProblem(null);
    // Ended sign-ins (signed out or past their expiry) are not "where you are signed in".
    const now = Date.now();
    setRows((r.data || []).filter((s: Row) => !s.revoked_at && (s.current || !s.expires_at || new Date(s.expires_at).getTime() > now)));
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function signOut(s: Row) {
    setBusyId(s.id);
    const d = await api("/sessions/" + s.id, { method: "DELETE" });
    setBusyId(null);
    setNote(d.ok ? <Banner kind="ok">Session signed out.</Banner> : <Banner kind="bad">{d.error}</Banner>);
    void load();
  }

  return (
    <Card title="Where you are signed in" id="sessions">
      <p className="set-lead">Sign out any device you do not recognise.</p>
      <div aria-live="polite" className="set-msg">{note}</div>
      {rows === null ? <div aria-busy="true"><SkeletonRows rows={2} /></div> : problem ? <Banner kind="bad">{problem}</Banner> : (
        <Table
          caption="Active sign-ins" captionHidden bare minWidth={480} getKey={(s) => s.id} rows={rows}
          columns={[
            { key: "created_at", header: "Started", rowHeader: true, render: (s) => <>{whenText(s.created_at)}{s.current ? <span className="set-here"> (this device)</span> : null}</> },
            { key: "expires_at", header: "Expires", render: (s) => whenText(s.expires_at) },
            { key: "act", header: <span className="sr-only">Action</span>, align: "right",
              render: (s) => s.current ? null : <Button size="sm" loading={busyId === s.id} loadingLabel="Signing out…" aria-label={"Sign out the session started " + whenText(s.created_at)} onClick={() => void signOut(s)}>Sign out</Button> },
          ]}
        />
      )}
    </Card>
  );
}

import { useEffect, useState } from "react";
import { api } from "../../lib";
import { Banner, Card, Icon, SkeletonRows } from "../../ui";

const NOTICE_VERSION = "v1";
type Purpose = "model_inference" | "tracing";
const CHOICES: { purpose: Purpose; title: string; text: string }[] = [
  { purpose: "model_inference", title: "Use an AI model to explain my numbers", text: "Without it you get rules-based replies only. The numbers do not change." },
  { purpose: "tracing", title: "Share diagnostic traces", text: "Metadata only, never your financial figures or messages." },
];

/** Each choice shows what is selected right now: the pressed button is filled and carries a tick, and a line says it in words. */
export function ConsentCard() {
  const [current, setCurrent] = useState<Partial<Record<Purpose, boolean>> | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [note, setNote] = useState<React.ReactNode>(null);
  const [busy, setBusy] = useState<Purpose | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      const r = await api("/privacy/consents");
      if (alive) { if (r.ok) {
        const data = r.data || {};
        const choices = data.choices;
        setCurrent(choices ? Object.fromEntries(CHOICES.map(({ purpose }) => [purpose, choices[purpose]?.granted])) : data);
      } else setProblem(r.error || "Could not load your choices."); }
    })();
    return () => { alive = false; };
  }, []);

  async function choose(purpose: Purpose, title: string, granted: boolean) {
    setBusy(purpose);
    const r = await api("/privacy/consents", { method: "POST", body: { purpose, granted, notice_version: NOTICE_VERSION } });
    setBusy(null);
    if (r.ok) {
      setCurrent((c) => ({ ...(c ?? {}), [purpose]: granted }));
      setNote(<Banner kind="ok">{`Saved: ${title} ${granted ? "allowed" : "not allowed"}.`}</Banner>);
    } else setNote(<Banner kind="bad">{r.error}</Banner>);
  }

  return (
    <Card title="Your choices">
      <p className="set-lead">Each choice is recorded with the date and notice version. You can change it any time.</p>
      <div aria-live="polite" className="set-msg">{note}</div>
      {problem ? <Banner kind="bad">{problem}</Banner> : current === null ? <div aria-busy="true"><SkeletonRows rows={2} /></div> : <ul className="set-choices">
        {CHOICES.map(({ purpose, title, text }) => {
          const known = current !== null && typeof current[purpose] === "boolean";
          const on = known && current![purpose] === true;
          const off = known && current![purpose] === false;
          return (
            <li key={purpose} className="set-choice">
              <div role="group" aria-label={title}>
                <p className="set-choice-title">{title}</p>
                <p className="set-choice-text">{text}</p>
                <div className="set-seg">
                  <button type="button" className="set-seg-btn" aria-pressed={on} disabled={busy === purpose} onClick={() => void choose(purpose, title, true)}>
                    {on ? <Icon name="check" size={16} /> : null}Allow
                  </button>
                  <button type="button" className="set-seg-btn" aria-pressed={off} disabled={busy === purpose} onClick={() => void choose(purpose, title, false)}>
                    {off ? <Icon name="check" size={16} /> : null}Do not allow
                  </button>
                </div>
                <p className="set-choice-now">{current === null ? "Checking your current choice…" : on ? "Current choice: Allowed" : off ? "Current choice: Not allowed" : "Current choice: Not recorded"}</p>
              </div>
            </li>
          );
        })}
      </ul>}
    </Card>
  );
}

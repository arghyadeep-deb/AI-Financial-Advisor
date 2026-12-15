import { useEffect, useState } from "react";
import { IconButton } from "./Button";
import { Icon } from "./Icons";

const EVENT = "advisor:toast";
type Detail = { message: string; ms: number };

/** Show a short confirmation from anywhere: toast("Profile saved."). Mount <ToastHost/> once (App does). */
export function toast(message: string, ms = 3000): void {
  window.dispatchEvent(new CustomEvent<Detail>(EVENT, { detail: { message, ms } }));
}

/** Floating confirmation: in 200 ms, out 120 ms, announced politely. One at a time. */
export function ToastHost() {
  const [msg, setMsg] = useState<string | null>(null);
  const [leaving, setLeaving] = useState(false);
  useEffect(() => {
    let t1 = 0, t2 = 0;
    const hide = () => { setLeaving(true); t2 = window.setTimeout(() => { setMsg(null); setLeaving(false); }, 120); };
    const on = (e: Event) => {
      const d = (e as CustomEvent<Detail>).detail;
      window.clearTimeout(t1); window.clearTimeout(t2);
      setLeaving(false); setMsg(d.message);
      t1 = window.setTimeout(hide, d.ms);
    };
    window.addEventListener(EVENT, on);
    return () => { window.removeEventListener(EVENT, on); window.clearTimeout(t1); window.clearTimeout(t2); };
  }, []);
  return (
    <div className="ui-toast-region" role="status" aria-live="polite">
      {msg ? (
        <div className={"ui-toast " + (leaving ? "ui-toast-out" : "ui-toast-in")}>
          <span>{msg}</span>
          <IconButton label="Dismiss" onClick={() => { setLeaving(true); window.setTimeout(() => { setMsg(null); setLeaving(false); }, 120); }}><Icon name="close" /></IconButton>
        </div>
      ) : null}
    </div>
  );
}

// Tax saving shown in more than one place (Reports Summary, the Investment plan card, Portfolio).
// Kept in one module so every screen words the saved Tax (preview) estimate the same way.
import { useEffect, useState } from "react";
import { api } from "../lib";
import { formatINR, formatPaise } from "../format";

/** Pilot preview features: the server says "disabled" (or 404s) unless PILOT_PREVIEW_FEATURES is on. */
export function useCapability(path: string): boolean {
  const [on, setOn] = useState(false);
  useEffect(() => {
    let live = true;
    void api(path).then((r) => { if (live) setOn(r.ok && !!r.data && r.data.state !== "disabled"); });
    return () => { live = false; };
  }, [path]);
  return on;
}

/** The saved Tax (preview) estimate, when the tab is on and an estimate was saved; null otherwise. */
export function useTaxEstimate(on: boolean): any {
  const [est, setEst] = useState<any>(null);
  useEffect(() => {
    if (!on) { setEst(null); return; }
    let live = true;
    void api("/tax-suggestions").then((r) => { if (live) setEst(r.ok && r.data?.state === "data" ? r.data.estimate : null); });
    return () => { live = false; };
  }, [on]);
  return est;
}

/** Summary's tax line: the analysis figure when it has one, else the saving from picking the lower regime in the Tax tab. */
export function taxSavingText(saved: unknown, est: any, taxOn: boolean): string {
  if (saved !== null && saved !== undefined) return formatINR(saved);
  if (est && est.status === "estimate") {
    const diff = Number(est.difference_old_minus_new_paise);
    if (est.lower_regime === "same" || diff === 0) return "₹0: both regimes come to about the same (Tax tab estimate)";
    if (Number.isFinite(diff)) return formatPaise(Math.abs(diff)) + " a year by choosing the " + (est.lower_regime === "old" ? "old" : "new") + " regime (Tax tab estimate)";
  }
  if (est && est.status === "outside_scope") return "Not available: outside what the tax estimate covers";
  return taxOn ? "Not worked out yet: fill in the Tax (preview) tab" : "Not available";
}

/** True when the saved Tax (preview) estimate gives a figure the Investment card can show in place of "Not available". */
export function hasTaxEstimateFigure(est: any): boolean {
  if (!est || est.status !== "estimate") return false;
  return est.lower_regime === "same" || Number.isFinite(Number(est.difference_old_minus_new_paise));
}

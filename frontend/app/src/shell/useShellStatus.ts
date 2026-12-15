import { useEffect, useState } from "react";
import { ANALYSIS_EVENT, aiFellBack, api, loadLast, session, state } from "../lib";
import type { FeatureKey } from "../routes";

/** What the shell can tell from the same API signals the screens use.
 *  true = on, false = switched off in the pilot ("Soon"), null = unknown (shown without "Soon").
 *  - statements / monthly report: GET /statement-formats -> enabled.
 *  - stocks: the last analysis says named products are gated (no picks alone is not "off").
 *  - household / protection: GET /capabilities/household and /capabilities/protection -> state "disabled" | "empty" | "data". */
export type Features = Record<FeatureKey, boolean | null>;

let formatsEnabled: boolean | null = null;
let formatsLoading = false;

async function loadFormats(done: () => void) {
  if (formatsEnabled !== null || formatsLoading || !session.active) return;
  formatsLoading = true;
  try {
    const r = await api("/statement-formats");
    if (r.ok && r.data && typeof r.data.enabled === "boolean") formatsEnabled = r.data.enabled;
  } finally { formatsLoading = false; done(); }
}

let capsLoaded = false;
let capsLoading = false;
const caps: { household: boolean | null; protection: boolean | null } = { household: null, protection: null };

async function loadCapabilities(done: () => void) {
  if (capsLoaded || capsLoading || !session.active) return;
  capsLoading = true;
  try {
    for (const key of ["household", "protection"] as const) {
      const r = await api("/capabilities/" + key);
      if (r.ok && r.data && typeof r.data.state === "string") caps[key] = r.data.state !== "disabled";
    }
    capsLoaded = true;
  } finally { capsLoading = false; done(); }
}

export type ShellStatus = {
  /** True when a section of the last analysis fell back to fixed rules because the AI failed or its text was rejected. */
  rulesOnly: boolean;
  features: Features;
};

/** Reads the last analysis on every route change (cached) and the statement switch once per sign-in. */
export function useShellStatus(route: string): ShellStatus {
  const [, bump] = useState(0);
  useEffect(() => {
    const on = () => bump((n) => n + 1);
    window.addEventListener(ANALYSIS_EVENT, on);
    return () => window.removeEventListener(ANALYSIS_EVENT, on);
  }, []);
  useEffect(() => {
    if (!session.active) { formatsEnabled = null; capsLoaded = false; caps.household = null; caps.protection = null; return; }
    void loadLast();
    void loadFormats(() => bump((n) => n + 1));
    void loadCapabilities(() => bump((n) => n + 1));
  }, [route]);

  const last = state.last as any;
  const inv = last?.results?.investment;
  // Off ("Soon") only when the server switched named ideas off. A plan that simply has no ideas, such as the
  // Moderate risk level, keeps Stocks in its place; the Stocks page says why it is empty.
  const gated = inv ? (inv.named_products?.status === "gated" ? true : (inv.stock_recommendations || []).length ? false : null) : null;
  return {
    rulesOnly: last && last.found ? aiFellBack(last) : false,
    features: { statements: formatsEnabled, stocks: gated === null ? null : !gated, household: caps.household, protection: caps.protection },
  };
}

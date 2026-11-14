// Typed wrappers over the shared HTTP/session/state modules. The token lives only in api.js memory (never storage).
import { api as rawApi, session as rawSession } from "./legacy/api.js";
import { state as rawState, resetState as rawReset, loadProfile as rawLoadProfile, loadLast as rawLoadLast, runAnalysis as rawRun } from "./legacy/state.js";
import { currentTheme as rawTheme, toggleTheme as rawToggle, themePreference as rawPreference, setThemePreference as rawSetPreference, subscribeTheme as rawSubscribe } from "./legacy/theme.js";
import { money as rawMoney, num as rawNum } from "./legacy/dom.js";

export type ApiResult<T = any> = { ok: boolean; status: number; data: T; error: string | null };
export type User = { id: number | string; name: string; email: string };
export type AppState = { user: User | null; profile: any; last: any; scenario: any };

export const api = rawApi as (path: string, opts?: Record<string, unknown>) => Promise<ApiResult>;
export const session = rawSession as { active: boolean; set(t: string): void; clear(): void; onChange(fn: (e: string) => void): void };
export const state = rawState as unknown as AppState;
export const resetState = rawReset as () => void;
export const loadProfile = rawLoadProfile as (force?: boolean) => Promise<any>;
/** Fired on window whenever the saved analysis was (re)loaded or a run finished, so the shell can refresh its AI status line. */
export const ANALYSIS_EVENT = "advisor:analysis";
const announce = () => { try { window.dispatchEvent(new Event(ANALYSIS_EVENT)); } catch { /* ignore */ } };
export const loadLast = (async (force?: boolean) => { const r = await rawLoadLast(force); announce(); return r; }) as (force?: boolean) => Promise<any>;
export const runAnalysis = (async (type: string, scenario?: unknown) => { const r = await rawRun(type, scenario); announce(); return r; }) as (type: string, scenario?: unknown) => Promise<ApiResult>;
export const currentTheme = rawTheme as () => "light" | "dark";
export const toggleTheme = rawToggle as () => "light" | "dark";
export type ThemePreference = "system" | "light" | "dark";
export const themePreference = rawPreference as () => ThemePreference;
export const setThemePreference = rawSetPreference as (pref: ThemePreference) => "light" | "dark";
/** Every theme control subscribes here, so the sidebar, More and Settings never disagree about the current theme. */
export const subscribeTheme = rawSubscribe as (fn: () => void) => () => void;
export const money = rawMoney as (n: unknown) => string;
export const num = rawNum as (n: unknown, digits?: number) => string;

export function section(name: string): any {
  const l = state.last;
  return (l && l.results && l.results[name]) || null;
}

export type ContributionState = "available" | "none" | "unknown";

/** Canonical integer paise only. Missing, null and invalid amounts never mean zero. */
export function contributionState(snapshot: any): ContributionState {
  const shortfall = snapshot?.shortfall_paise;
  if (Number.isSafeInteger(shortfall) && shortfall > 0) return "none";
  const amount = snapshot?.available_contribution_paise;
  if (!Number.isSafeInteger(amount) || amount < 0) return "unknown";
  return amount === 0 ? "none" : "available";
}

/** Preserve the canonical explanation; legacy snapshots can identify missing fields instead. */
export function contributionReason(snapshot: any): string {
  if (typeof snapshot?.contribution_reason === "string" && snapshot.contribution_reason.trim()) return snapshot.contribution_reason;
  const missing = Array.isArray(snapshot?.missing_inputs)
    ? snapshot.missing_inputs.filter((v: unknown): v is string => typeof v === "string" && !!v.trim()) : [];
  return missing.length
    ? `Missing information: ${missing.map((v: string) => v.replace(/_/g, " ")).join(", ")}. Update your profile so capacity can be worked out.`
    : "Some numbers we need are missing. Update your profile so capacity can be worked out. We don't guess them.";
}

/**
 * Legacy advice-withholding predicate, NOT a statement that the amount is zero.
 * Keep unknown withheld until Dashboard/Portfolio/Reports owners migrate their inverse gates
 * to contributionState(snapshot) === "available". New display code must use the state above.
 */
export function nothingToInvest(snapshot: any): boolean {
  return contributionState(snapshot) !== "available";
}

export { compactInr } from "./format";

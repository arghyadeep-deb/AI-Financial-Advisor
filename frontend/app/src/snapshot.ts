// The finance snapshot the person is looking at: one remembered id, shared by every screen.
// Analysis and chat requests carry it as `expected_snapshot_id`; the server answers 409 when the numbers moved on.
import { api as rawApi, session as rawSession } from "./legacy/api.js";

type Api = (path: string, opts?: Record<string, unknown>) => Promise<{ ok: boolean; status: number; data: any; error: string | null }>;
const api = rawApi as Api;

export const SNAPSHOT_EVENT = "advisor:snapshot";
export const SNAPSHOT_CHANGED_TEXT = "Your numbers changed while you were working, so we reloaded them.";

let currentId: string | null = null;
let current: any = null;
let epoch = 0;          // bumps whenever the remembered id moves from one id to a different one
let loadSeq = 0;
let installed = false;

const announce = () => { try { window.dispatchEvent(new Event(SNAPSHOT_EVENT)); } catch { /* ignore */ } };

export const currentSnapshotId = (): string | null => currentId;
export const currentSnapshot = (): any => current;
/** A request remembers this when it starts; if it differs when the reply lands, the reply is out of date. */
export const snapshotEpoch = (): number => epoch;

function remember(id: string | null, snapshot: any) {
  if (currentId !== null && id !== null && id !== currentId) epoch++;
  currentId = id;
  current = snapshot;
  announce();
}

/** Loads GET /finance-snapshot. The newest call wins; an older reply that lands late is ignored. */
export async function loadSnapshot(): Promise<{ id: string | null; snapshot: any } | null> {
  install();
  const mine = ++loadSeq;
  const r = await api("/finance-snapshot");
  if (mine !== loadSeq) return { id: currentId, snapshot: current };
  if (!r.ok || !r.data) return null;
  const id = r.data.found && typeof r.data.snapshot_id === "string" ? r.data.snapshot_id : null;
  remember(id, r.data.found ? r.data.snapshot : null);
  return { id, snapshot: current };
}

export function forgetSnapshot() { currentId = null; current = null; epoch = 0; loadSeq++; announce(); }

/** The 409 the server sends when expected_snapshot_id is out of date. */
export function isStaleSnapshot(status: number | undefined, data: any): boolean {
  return status === 409 && data?.detail?.code === "stale_snapshot";
}

/** Coming back to the tab is when numbers most often moved on elsewhere. */
function install() {
  if (installed) return;
  installed = true;
  const refresh = () => { if (rawSession.active && document.visibilityState !== "hidden") void loadSnapshot(); };
  window.addEventListener("focus", refresh);
  document.addEventListener("visibilitychange", refresh);
  rawSession.onChange((e: string) => { if (e === "logout") forgetSnapshot(); });
}

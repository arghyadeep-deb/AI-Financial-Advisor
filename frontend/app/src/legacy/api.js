// HTTP layer.  The bearer token lives ONLY in this module's memory (not localStorage / sessionStorage / readable
// cookies), so injected script cannot read it from storage. To survive a reload or a server restart, sign-in also
// sets an HttpOnly, SameSite=Strict cookie scoped to /auth that script cannot read; resumeSession() trades it
// for a new access token.
import { uid } from "./dom.js";

const meta = document.querySelector('meta[name="api-base"]');
const BASE = (meta && meta.content) || "";

let token = null;
const listeners = new Set();

export const session = {
  get active() { return token !== null; },
  set(t) { token = t; },
  clear() { token = null; listeners.forEach((fn) => fn("logout")); },
  onChange(fn) { listeners.add(fn); },
};

// The user id inside an access token (its "sub" claim), or null if it can't be read. Used only to compare.
function tokenUser(t) {
  try {
    const part = String(t).split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const sub = JSON.parse(atob(part + "===".slice((part.length + 3) % 4))).sub;
    return sub === undefined || sub === null ? null : String(sub);
  } catch (e) {
    return null;
  }
}

let resuming = null;
// Ask the server for a new access token using the stay-signed-in cookie. Resolves to the sign-in data or null.
// Concurrent callers share one request.
export function resumeSession() {
  if (!resuming) {
    resuming = (async () => {
      try {
        const res = await fetch(BASE + "/auth/resume", {
          method: "POST", credentials: "same-origin",
          headers: { Accept: "application/json", "X-Advisor-Resume": "1" },
        });
        if (!res.ok) return null;
        const data = await res.json();
        if (!data || typeof data.access_token !== "string") return null;
        token = data.access_token;
        return data;
      } catch (e) {
        return null;
      } finally {
        setTimeout(() => { resuming = null; }, 0);
      }
    })();
  }
  return resuming;
}

export function errorText(data, status) {
  if (Array.isArray(data?.field_errors) && data.field_errors.length) {
    return data.field_errors.map((e) => {
      const field = typeof e.field === "string" && e.field ? e.field.replace(/_/g, " ") : "Field";
      return field + ": " + (e.message || "invalid");
    }).join("; ");
  }
  const d = data && typeof data === "object" && "detail" in data ? data.detail : data;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) {
    return d.map((e) => {
      const where = Array.isArray(e.loc) ? e.loc.filter((x) => x !== "body").join(".") : "";
      return (where ? where + ": " : "") + (e.msg || "invalid");
    }).join("; ");
  }
  if (d && typeof d === "object") {
    const fields = Array.isArray(d.fields) && d.fields.length ? " (" + d.fields.join(", ") + ")" : "";
    return (d.message || d.code || "Request failed") + fields;
  }
  if (status === 429) return "Too many attempts. Please wait and try again.";
  if (status >= 500) return "The server had a problem. Please try again.";
  return "Request failed.";
}

// reauth: true means a 401 is a WRONG PASSWORD for a sensitive action, not an ended session: keep the user signed in.
export async function api(path, { method = "GET", body, raw, contentType, auth = true, signal, reauth = false, retried = false } = {}) {
  const headers = { Accept: "application/json" };
  if (raw !== undefined) headers["Content-Type"] = contentType || "application/octet-stream";   // raw file bytes
  else if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth && token) headers.Authorization = "Bearer " + token;
  let res;
  try {
    const payload = raw !== undefined ? raw : (body === undefined ? undefined : JSON.stringify(body));
    res = await fetch(BASE + path, { method, headers, body: payload, signal });
  } catch (e) {
    return { ok: false, status: 0, data: null, error: "Cannot reach the server. Check your connection." };
  }
  let data = null;
  if (res.status !== 204) {
    try { data = await res.json(); } catch (e) { data = null; }
  }
  if (res.status === 401 && auth && token && !reauth) {
    // The access token may simply have expired: try the stay-signed-in cookie once before ending the session.
    // Only carry on as the same person: another tab may have signed in as someone else since this page loaded.
    const before = tokenUser(token);
    const resumed = !retried && path !== "/auth/logout" ? await resumeSession() : null;
    if (resumed && before !== null && String(resumed.user_id) === before) {
      return api(path, { method, body, raw, contentType, auth, signal, reauth, retried: true });
    }
    session.clear();
    return { ok: false, status: 401, data, error: "Your session has ended. Please log in again." };
  }
  return { ok: res.ok, status: res.status, data, error: res.ok ? null : errorText(data, res.status) };
}

// POST /chat/stream.  Server-sent-event frames can be split across network chunks: buffer until a blank line.
// A reply that stalls longer than this is abandoned. The message stays on the page and Retry reuses the same
// client_message_id, so the server answers once even if the first attempt was still running.
// A browser test may set window.__CHAT_TIMEOUT_MS before the app loads; production uses the default.
export const CHAT_TIMEOUT_MS = Number(globalThis.__CHAT_TIMEOUT_MS) || 90000;
export const CHAT_TIMEOUT_TEXT = "The advisor took too long to answer. Your message was kept; press Retry.";

export async function streamChat({ message, threadId, clientMessageId, onChunk, signal, expectedSnapshotId }) {
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, CHAT_TIMEOUT_MS);
  if (signal) signal.addEventListener("abort", () => controller.abort());
  const finish = (result) => { clearTimeout(timer); return result; };
  let res;
  try {
    res = await fetch(BASE + "/chat/stream", {
      method: "POST", signal: controller.signal,
      headers: { "Content-Type": "application/json", Authorization: "Bearer " + token, Accept: "text/event-stream" },
      body: JSON.stringify({ message, thread_id: threadId || null, client_message_id: clientMessageId || uid(), ...(expectedSnapshotId ? { expected_snapshot_id: expectedSnapshotId } : {}) }),
    });
  } catch (e) {
    if (timedOut) return finish({ ok: false, error: CHAT_TIMEOUT_TEXT, retryable: true, timeout: true });
    return finish({ ok: false, error: "Cannot reach the server.", retryable: true });
  }
  if (res.status === 401) { session.clear(); return finish({ ok: false, error: "Your session has ended.", retryable: false }); }
  if (!res.ok || !res.body) {
    let data = null;
    try { data = await res.json(); } catch (e) { /* ignore */ }
    if (res.status === 409 && data?.detail?.code === "stale_snapshot") return finish({ ok: false, stale: true, error: "Your numbers changed since this page loaded.", retryable: false });
    return finish({ ok: false, error: errorText(data, res.status), retryable: res.status >= 500 });
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  let out = { ok: false, error: "The reply was interrupted. Retry to complete it.", retryable: true, threadId };
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      let idx;
      while ((idx = buf.indexOf("\n\n")) !== -1) {
        const frame = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        for (const line of frame.split("\n")) {
          if (!line.startsWith("data:")) continue;
          let ev;
          try { ev = JSON.parse(line.slice(5).trim()); } catch (e) { continue; }
          if (ev.thread_id) out.threadId = ev.thread_id;
          if (ev.chunk) onChunk(ev.chunk);
          if (ev.error) out = { ...out, ok: false, error: ev.error, retryable: !!ev.retryable };
          if (ev.done) out = { ok: true, threadId: ev.thread_id || out.threadId, reply: ev.full_reply || "", status: ev.status || "ok", replayed: !!ev.replayed, reply_source: ev.reply_source, figures_used: ev.figures_used || [] };
        }
      }
    }
  } catch (e) {
    if (timedOut) return finish({ ok: false, error: CHAT_TIMEOUT_TEXT, retryable: true, threadId: out.threadId, timeout: true });
    if (e && e.name === "AbortError") return finish({ ok: false, error: "Cancelled.", retryable: true, threadId: out.threadId });
  }
  return finish(out);
}

// Authenticated file download (the token never leaves this module). Returns a Blob or null.
export async function fetchBlob(path) {
  try {
    const res = await fetch(BASE + path, { headers: token ? { Authorization: "Bearer " + token } : {} });
    if (res.status === 401) { session.clear(); return null; }
    return res.ok ? await res.blob() : null;
  } catch (e) { return null; }
}

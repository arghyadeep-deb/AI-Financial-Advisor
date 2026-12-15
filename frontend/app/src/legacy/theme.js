// Light / dark toggle.  Default follows the system; a click stores an explicit choice (a per-device preference only).
// Every toggle subscribes, so a change made in one place (sidebar, More, Settings) updates all of them.
const root = document.documentElement;
const media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
const listeners = new Set();

function notify() {
  listeners.forEach((fn) => { try { fn(); } catch (e) { /* a broken listener must not block the others */ } });
}

/** Subscribe to theme changes (explicit choice or, when following the system, an OS change). Returns an unsubscribe. */
export function subscribeTheme(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

if (media && media.addEventListener) media.addEventListener("change", notify);

export function currentTheme() {
  const t = root.getAttribute("data-theme");
  if (t === "light" || t === "dark") return t;
  return media && media.matches ? "dark" : "light";
}

export function toggleTheme() {
  const next = currentTheme() === "dark" ? "light" : "dark";
  root.setAttribute("data-theme", next);
  try { localStorage.setItem("theme", next); } catch (e) { /* ignore */ }
  notify();
  return next;
}

/** The saved choice: "light" or "dark" when the user picked one, otherwise "system" (the default for new users). */
export function themePreference() {
  try {
    const s = localStorage.getItem("theme");
    if (s === "light" || s === "dark") return s;
  } catch (e) { /* no storage: follow the system */ }
  return "system";
}

/** Apply and remember a choice. "system" removes the explicit attribute and the saved value so the OS setting applies again. */
export function setThemePreference(pref) {
  try {
    if (pref === "system") localStorage.removeItem("theme");
    else localStorage.setItem("theme", pref);
  } catch (e) { /* ignore: the choice still applies for this page */ }
  if (pref === "system") root.removeAttribute("data-theme");
  else root.setAttribute("data-theme", pref);
  notify();
  return currentTheme();
}

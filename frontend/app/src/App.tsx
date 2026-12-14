import { useEffect, useLayoutEffect, useReducer, useRef } from "react";
import { session, resetState, resumeSession, state } from "./lib";
import { ROUTES, currentRoute, go } from "./routes";
import { Shell } from "./Shell";
import { ToastHost } from "./ui";

// The browser must not restore an old scroll offset when the hash changes: every screen opens at the top with its title in view.
if ("scrollRestoration" in history) history.scrollRestoration = "manual";

// One attempt per page load to pick the session back up from the stay-signed-in cookie.
let resumeChecked = false;

export function App() {
  const [, bump] = useReducer((n: number) => n + 1, 0);
  const mainRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const onHash = () => bump();
    window.addEventListener("hashchange", onHash);
    session.onChange(() => { resetState(); go("login"); bump(); });
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const route = currentRoute();
  const def = ROUTES[route];

  // Public pages (landing, sample, privacy) make no API calls, so the cookie is only tried
  // on a signed-in screen, or on login/sign-up to skip the form when it still works.
  useEffect(() => {
    if (resumeChecked) return;
    if (session.active) { resumeChecked = true; bump(); return; }
    if (def.public && route !== "login" && route !== "signup") return;
    resumeSession().then((d) => {
      if (d && !state.user) state.user = { id: d.user_id, name: d.full_name, email: d.email };
      resumeChecked = true;
      bump();
    });
  }, [route, def]);

  useEffect(() => {
    if (!resumeChecked) return;
    if (!def.public && !session.active) go("login");
    else if (def.public && session.active && (route === "login" || route === "signup")) go("dashboard");
    document.title = route === "" ? def.title : def.title + " - Advisor";
  }, [route, def, resumeChecked]);

  // Top of the page, before paint and once more after the screen has mounted. Focus goes to <main> without scrolling to it.
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    mainRef.current?.focus({ preventScroll: true });
    const id = requestAnimationFrame(() => window.scrollTo(0, 0));
    return () => cancelAnimationFrame(id);
  }, [route]);

  if (!resumeChecked && !def.public) return null;
  if (!def.public && !session.active) return null;
  if (def.public && session.active && (route === "login" || route === "signup")) return null;

  const View = def.view;
  return (
    <>
      <Shell route={route} mainRef={mainRef}>
        {def.public ? <View key={route} /> : <div className="ui-page" key={route}><View /></div>}
      </Shell>
      <ToastHost />
    </>
  );
}

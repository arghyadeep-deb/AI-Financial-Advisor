import { useEffect, useLayoutEffect, useReducer, useRef } from "react";
import { session, resetState } from "./lib";
import { ROUTES, currentRoute, go } from "./routes";
import { Shell } from "./Shell";
import { ToastHost } from "./ui";

// The browser must not restore an old scroll offset when the hash changes: every screen opens at the top with its title in view.
if ("scrollRestoration" in history) history.scrollRestoration = "manual";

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

  useEffect(() => {
    if (!def.public && !session.active) go("login");
    else if (def.public && session.active && (route === "login" || route === "signup")) go("dashboard");
    document.title = route === "" ? def.title : def.title + " - Advisor";
  }, [route, def]);

  // Top of the page, before paint and once more after the screen has mounted. Focus goes to <main> without scrolling to it.
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    mainRef.current?.focus({ preventScroll: true });
    const id = requestAnimationFrame(() => window.scrollTo(0, 0));
    return () => cancelAnimationFrame(id);
  }, [route]);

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

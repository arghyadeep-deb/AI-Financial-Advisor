import { useEffect, useState, useSyncExternalStore, type ReactNode, type RefObject } from "react";
import { api, session, state, currentTheme, toggleTheme, subscribeTheme } from "./lib";
import { NAV_GROUPS, ROUTES, navKeys, type Tab } from "./routes";
import { useShellStatus, type Features } from "./shell/useShellStatus";
import { BrandMark, Icon, IconButton, IconLink, type IconName } from "./ui";
import { LinkButton } from "./ui";
import "./styles/shell.css";

const DESKTOP = "(min-width: 960px)";

function useDesktop(): boolean {
  return useSyncExternalStore(
    (cb) => { const m = window.matchMedia(DESKTOP); m.addEventListener("change", cb); return () => m.removeEventListener("change", cb); },
    () => window.matchMedia(DESKTOP).matches,
    () => true,
  );
}

/** Light / dark toggle as an icon button. The accessible name says what a press will do. */
export function ThemeToggle({ className }: { className?: string }) {
  // Read from the shared theme store, so this icon and label follow Settings and More too.
  const theme = useSyncExternalStore(subscribeTheme, currentTheme, currentTheme);
  const dark = theme === "dark";
  return (
    <IconButton className={className} label={dark ? "Switch to light mode" : "Switch to dark mode"} onClick={() => toggleTheme()}>
      <Icon name={dark ? "sun" : "moon"} />
    </IconButton>
  );
}

export async function logout() {
  await api("/auth/logout", { method: "POST" });
  session.clear();
}

export function initialsOf(name: string): string {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("") || "?";
}

function NavItem({ k, route, features }: { k: string; route: string; features: Features }) {
  const r = ROUTES[k];
  const nav = r.nav!;
  const soon = nav.feature ? features[nav.feature] === false : false;
  return (
    <a href={"#/" + k} className="ui-nav-item" aria-label={nav.label} aria-current={k === route ? "page" : undefined}>
      <Icon name={nav.icon} />
      <span>{nav.label}</span>
      {soon ? <span className="ui-soon">Soon</span> : null}
    </a>
  );
}

function AiLine({ rulesOnly }: { rulesOnly: boolean }) {
  return (
    <div className="ui-ai-line">
      <span className={"ui-dot " + (rulesOnly ? "ui-dot-neutral" : "ui-dot-ok")} aria-hidden="true" />
      <span>{rulesOnly ? "The latest analysis used fixed rules; AI explanation was unavailable or incomplete." : "Fixed rules calculate results; optional AI may explain them."}</span>
    </div>
  );
}

function Sidebar({ route, features, rulesOnly }: { route: string; features: Features; rulesOnly: boolean }) {
  const name = state.user?.name ?? "";
  const primary = ["dashboard", "planning", "portfolio", "reports", ...(features.statements === true ? ["statements"] : [])];
  const rest = NAV_GROUPS.flatMap((g) => navKeys(g)).filter((k) => !primary.includes(k));
  const isOff = (k: string) => { const f = ROUTES[k].nav?.feature; return !!f && features[f] === false; };
  const active = rest.filter((k) => !isOff(k)), off = rest.filter(isOff);
  return (
    <aside className="ui-side">
      <div className="ui-side-scroll">
        <a className="ui-brand" href="#/dashboard"><BrandMark /><span>Advisor</span></a>
        <nav aria-label="Main">
          <div className="ui-nav-group">
            <div className="ui-nav-label">Main</div>
            <a href="#/chat" className="ui-nav-item ui-nav-ask" aria-label="Ask the advisor" aria-current={route === "chat" ? "page" : undefined}>
              <Icon name="chat" />
              <span>Ask</span>
            </a>
            {primary.map((k) => <NavItem key={k} k={k} route={route} features={features} />)}
          </div>
          <details className="ui-nav-group">
            <summary className="ui-nav-label">More areas</summary>
            {active.map((k) => <NavItem key={k} k={k} route={route} features={features} />)}
            {off.length ? <div className="ui-nav-sublabel">Not available yet</div> : null}
            {off.map((k) => <NavItem key={k} k={k} route={route} features={features} />)}
          </details>
        </nav>
      </div>
      <div className="ui-side-foot">
        <AiLine rulesOnly={rulesOnly} />
        <div className="ui-acct">
          <a className="ui-acct-link" href="#/profile" aria-label={"Profile, " + name} aria-current={route === "profile" ? "page" : undefined}>
            <span className="ui-avatar" aria-hidden="true">{initialsOf(name)}</span>
            <span className="who-name">{name}</span>
          </a>
          <IconLink label="Settings" href="#/settings" aria-current={route === "settings" ? "page" : undefined}><Icon name="gear" /></IconLink>
          <ThemeToggle />
        </div>
        <button type="button" className="ui-nav-item ui-logout" onClick={logout}><Icon name="logout" /><span>Log out</span></button>
      </div>
    </aside>
  );
}

const TABS: { tab: Tab; label: string; to: string; icon: IconName }[] = [
  { tab: "home", label: "Home", to: "dashboard", icon: "home" },
  { tab: "plan", label: "Plan", to: "planning", icon: "plan" },
  { tab: "credit", label: "Credit", to: "credit", icon: "card" },
  { tab: "ask", label: "Ask", to: "chat", icon: "chat" },
];

function PhoneTopBar({ route }: { route: string }) {
  const r = ROUTES[route];
  return (
    <header className="ui-topbar">
      <BrandMark />
      <span className="ui-topbar-title">{r.title}</span>
      <IconLink label="Menu" href="#/more" aria-current={route === "more" ? "page" : undefined}><Icon name="menu" size={20} /></IconLink>
    </header>
  );
}

function PhoneTabBar({ route }: { route: string }) {
  const r = ROUTES[route];
  return (
    <nav className="ui-tabbar" aria-label="Primary">
      {TABS.map((t) => (
        <a key={t.tab} href={"#/" + t.to} className="ui-tab" aria-current={r.tab === t.tab ? "page" : undefined}>
          <Icon name={t.icon} size={20} /><span>{t.label}</span>
        </a>
      ))}
      <a href="#/more" className="ui-tab" aria-current={!r.tab ? "page" : undefined}><Icon name="more" size={20} /><span>More</span></a>
    </nav>
  );
}

function PublicHeader({ signedIn, route }: { signedIn: boolean; route: string }) {
  // On the log in and sign up pages the form holds the one lime action; the header link stays quiet.
  const onAuth = route === "login" || route === "signup";
  return (
    <header className="ui-pubhead">
      <a className="ui-brand" href="#/"><BrandMark /><span>Advisor</span></a>
      <div className="ui-pubhead-actions">
        <ThemeToggle />
        {signedIn ? <LinkButton variant="primary" size="sm" href="#/dashboard">Open dashboard</LinkButton> : (
          <>
            <LinkButton variant="ghost" size="sm" href="#/login" className="ui-pub-login">Log in</LinkButton>
            <LinkButton variant={onAuth ? "secondary" : "primary"} size="sm" href="#/signup">Create account</LinkButton>
          </>
        )}
      </div>
    </header>
  );
}

/** The frame around every screen: sidebar (desktop), top bar and tab bar (phone), or the public header. The screen goes inside <main>. */
export function Shell({ route, mainRef, children }: { route: string; mainRef: RefObject<HTMLElement>; children: ReactNode }) {
  const signedIn = session.active;
  const desktop = useDesktop();
  const status = useShellStatus(route);
  const def = ROUTES[route];

  useEffect(() => { document.body.classList.toggle("is-app", signedIn && !def.public); }, [signedIn, def.public]);

  if (!signedIn || def.public) {
    return (
      <div className="ui-frame ui-frame-public">
        <PublicHeader signedIn={signedIn} route={route} />
        <main id="main" tabIndex={-1} ref={mainRef} className="ui-main-public">{children}</main>
      </div>
    );
  }
  const main = <main id="main" tabIndex={-1} ref={mainRef} className="ui-main">{children}</main>;
  // <main> keeps the same place in the tree at every width, so turning a tablet or resizing a window across the
  // desktop breakpoint does not remount the screen (which would drop unsaved drafts and an answer still arriving).
  return (
    <div className={"ui-frame " + (desktop ? "ui-frame-desktop" : "ui-frame-phone")}>
      {desktop ? <Sidebar route={route} features={status.features} rulesOnly={status.rulesOnly} /> : <PhoneTopBar route={route} />}
      {main}
      {desktop ? null : <PhoneTabBar route={route} />}
    </div>
  );
}


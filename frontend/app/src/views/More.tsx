import { useEffect, useState } from "react";
import { state } from "../lib";
import { NAV_GROUPS, ROUTES, navKeys } from "../routes";
import { useShellStatus } from "../shell/useShellStatus";
import { Icon, PageHeader } from "../ui";
import { logout } from "../Shell";
import { setThemePreference, subscribeTheme, themePreference, type ThemePreference } from "../lib";

const HIDE = new Set(["dashboard", "planning", "credit", "chat"]);   // already in the bottom tab bar
const THEME_OPTIONS: { value: ThemePreference; label: string; hint: string }[] = [
  { value: "system", label: "System", hint: "Follows your device setting" },
  { value: "light", label: "Light", hint: "Silver and white surfaces" },
  { value: "dark", label: "Dark", hint: "Blue-black surfaces" },
];

/** Phone "More" page: every route that is not a tab, plus profile, settings, appearance and log out. */
export function More() {
  const { features } = useShellStatus("more");
  const [pref, setPref] = useState<ThemePreference>(themePreference());
  // Stay in step with the sidebar toggle and Settings.
  useEffect(() => subscribeTheme(() => setPref(themePreference())), []);
  const name = state.user?.name ?? "";
  // Same rule as the sidebar: a screen the server has switched off is listed once, under "Not available yet".
  const off = NAV_GROUPS.flatMap((g) => navKeys(g)).filter((k) => { const feature = ROUTES[k].nav?.feature; return !!feature && features[feature] === false; });
  return (
    <>
      <PageHeader title="More" subtitle="Everything else in Advisor." />
      {NAV_GROUPS.map((g) => {
        const keys = navKeys(g).filter((k) => !HIDE.has(k) && !(ROUTES[k].nav?.feature && features[ROUTES[k].nav!.feature!] === false));
        if (!keys.length) return null;
        return (
          <section key={g} className="ui-more-group" aria-label={g}>
            <div className="ui-more-label">{g}</div>
            <ul className="ui-more-list">
              {keys.map((k) => {
                const n = ROUTES[k].nav!;
                const soon = n.feature ? features[n.feature] === false : false;
                return (
                  <li key={k}><a href={"#/" + k}><Icon name={n.icon} size={20} /><span>{n.label}</span>{soon ? <span className="ui-soon">Soon</span> : null}</a></li>
                );
              })}
            </ul>
          </section>
        );
      })}
      {off.length ? (
        <section className="ui-more-group" aria-label="Not available yet">
          <div className="ui-more-label">Not available yet</div>
          <ul className="ui-more-list">
            {off.map((k) => { const n = ROUTES[k].nav!; return <li key={k}><a href={"#/" + k}><Icon name={n.icon} size={20} /><span>{n.label}</span><span className="ui-soon">Soon</span></a></li>; })}
          </ul>
        </section>
      ) : null}
      <section className="ui-more-group" aria-labelledby="more-appearance">
        <div className="ui-more-label" id="more-appearance">Appearance</div>
        <fieldset className="ui-theme-choice">
          <legend className="sr-only">Theme</legend>
          {THEME_OPTIONS.map((o) => (
            <label key={o.value} className="ui-theme-option">
              <input
                type="radio"
                name="theme-preference"
                value={o.value}
                checked={pref === o.value}
                onChange={() => { setThemePreference(o.value); setPref(o.value); }}
              />
              <span className="ui-theme-option-text"><strong>{o.label}</strong><small>{o.hint}</small></span>
            </label>
          ))}
        </fieldset>
      </section>
      <section className="ui-more-group" aria-label="Account">
        <div className="ui-more-label">Account</div>
        <ul className="ui-more-list">
          <li><a href="#/profile"><Icon name="user" size={20} /><span>Profile</span><span className="ui-soon">{name}</span></a></li>
          <li><a href="#/settings"><Icon name="gear" size={20} /><span>Settings</span></a></li>
          <li><button type="button" onClick={logout}><Icon name="logout" size={20} /><span>Log out</span></button></li>
        </ul>
      </section>
    </>
  );
}

import { useEffect, useState } from "react";
import { Card, PageHeader } from "../ui";
import { setThemePreference, subscribeTheme, themePreference, type ThemePreference } from "../lib";
import { NotificationPrefs } from "./reminders/NotificationPrefs";
import { SessionsCard } from "./settings/SessionsCard";
import { PasswordCard } from "./settings/PasswordCard";
import { ConsentCard } from "./settings/ConsentCard";
import { ExportCard, DeleteCard } from "./settings/DataCards";
import { SupportCard } from "./settings/SupportCard";
import "./reminders/reminders.css";
import "./settings/settings.css";

const THEME_CHOICES: { value: ThemePreference; label: string; hint: string }[] = [
  { value: "system", label: "System", hint: "Follows your device setting" },
  { value: "light", label: "Light", hint: "Silver and white surfaces" },
  { value: "dark", label: "Dark", hint: "Blue-black surfaces" },
];

/** Appearance: the same preference as the More page (one shared implementation in lib). */
function AppearanceCard() {
  const [pref, setPref] = useState<ThemePreference>(themePreference());
  useEffect(() => subscribeTheme(() => setPref(themePreference())), []);
  return (
    <Card title="Theme">
      <fieldset className="ui-theme-choice">
        <legend className="sr-only">Theme</legend>
        {THEME_CHOICES.map((o) => (
          <label key={o.value} className="ui-theme-option">
            <input type="radio" name="settings-theme" value={o.value} checked={pref === o.value}
              onChange={() => { setThemePreference(o.value); setPref(o.value); }} />
            <span className="ui-theme-option-text"><strong>{o.label}</strong><small>{o.hint}</small></span>
          </label>
        ))}
      </fieldset>
    </Card>
  );
}

const JUMPS: [string, string][] = [["set-look", "Appearance"], ["set-security", "Sign-in and security"], ["set-privacy", "Privacy and notices"], ["set-help", "Help and data"]];

/** The hash holds the route, so a section jump scrolls and moves focus without changing it. */
function jump(id: string) {
  const heading = document.getElementById(id);
  if (!heading) return;
  heading.tabIndex = -1;
  heading.focus({ preventScroll: true });
  // Scroll the window itself, below the sticky top bar on phones; the section's own top is the target.
  const section = heading.closest("section") ?? heading;
  const bar = document.querySelector(".ui-topbar");
  const barHeight = bar && getComputedStyle(bar).position === "sticky" ? bar.getBoundingClientRect().height : 0;
  const top = section.getBoundingClientRect().top + window.scrollY - barHeight - 16;
  window.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
  section.classList.remove("set-flash"); void (section as HTMLElement).offsetWidth; section.classList.add("set-flash");
}

export function Settings() {
  return (
    <>
      <PageHeader title="Settings" subtitle="Your sign-ins, password, privacy choices and notifications." />
      <nav className="set-jump" aria-label="Settings sections">
        {JUMPS.map(([id, label]) => <a key={id} href="#/settings" onClick={(e) => { e.preventDefault(); jump(id); }}>{label}</a>)}
      </nav>
      <section className="set-group" aria-labelledby="set-look"><h2 id="set-look" className="set-group-h">Appearance</h2><div className="set-grid"><AppearanceCard /></div></section>
      <section className="set-group" aria-labelledby="set-security"><h2 id="set-security" className="set-group-h">Sign-in and security</h2>
        <div className="set-grid"><div className="set-full"><SessionsCard /></div><PasswordCard /></div></section>
      <section className="set-group" aria-labelledby="set-privacy"><h2 id="set-privacy" className="set-group-h">Privacy and notices</h2>
        <div className="set-grid"><ConsentCard />
          <Card title="Notifications">
            <NotificationPrefs where="settings" />
            <p className="set-card-note">Your notices are on the <a href="#/reminders">Reminders</a> page.</p>
            <p className="set-card-note">Read the <a href="#/privacy">Privacy Policy</a> and <a href="#/terms">Terms of Service</a> (pilot drafts).</p>
          </Card></div></section>
      <section className="set-group" aria-labelledby="set-help"><h2 id="set-help" className="set-group-h">Help and your data</h2>
        <div className="set-grid"><SupportCard /><ExportCard /></div></section>
      <section className="set-group set-danger" aria-labelledby="set-danger"><h2 id="set-danger" className="set-group-h">Delete account</h2>
        <p className="set-danger-note">This is separate from everything above and cannot be undone.</p>
        <div className="set-grid"><DeleteCard /></div></section>
    </>
  );
}

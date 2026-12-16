import type { ComponentType } from "react";
import type { IconName } from "./ui/Icons";
import { Landing } from "./views/Landing";
import { Auth } from "./views/Auth";
import { ForgotPassword, ResetPassword } from "./views/PasswordReset";
import { Demo } from "./views/Demo";
import { Privacy, Terms } from "./views/Legal";
import { Dashboard } from "./views/Dashboard";
import { Monthly } from "./views/Monthly";
import { Statements } from "./views/Statements";
import { Planning } from "./views/Planning";
import { Reports } from "./views/Reports";
import { Health } from "./views/Health";
import { Portfolio } from "./views/Portfolio";
import { Stocks } from "./views/Stocks";
import { Credit } from "./views/Credit";
import { Chat } from "./views/Chat";
import { Household } from "./views/Household";
import { Protection } from "./views/Protection";
import { Reminders } from "./views/Reminders";
import { Profile } from "./views/Profile";
import { Settings } from "./views/Settings";
import { More } from "./views/More";

export type NavGroup = "Money" | "Analysis" | "More";
/** Which pilot switch decides the quiet "Soon" label in navigation (see shell/useShellStatus). */
export type FeatureKey = "statements" | "stocks" | "household" | "protection";
/** Phone bottom tabs: the same core order as the desktop sidebar (overview, plan, credit, ask). Everything else is under More. */
export type Tab = "home" | "plan" | "credit" | "ask";

export type Route = {
  view: ComponentType;
  /** Page name: document title ("Health - Advisor") and the phone top bar. */
  title: string;
  public?: boolean;
  /** In the sidebar and on the More page. Routes without it (profile, settings, more) are reached from the account row. */
  nav?: { label: string; icon: IconName; group: NavGroup; feature?: FeatureKey };
  /** Which bottom tab lights up on a phone. */
  tab?: Tab;
};

export const ROUTES: Record<string, Route> = {
  "": { view: Landing, title: "Advisor - personal finance", public: true },
  demo: { view: Demo, title: "Sample", public: true },
  login: { view: () => <Auth mode="login" />, title: "Log in", public: true },
  signup: { view: () => <Auth mode="signup" />, title: "Create account", public: true },
  privacy: { view: Privacy, title: "Privacy Policy", public: true },
  terms: { view: Terms, title: "Terms of Service", public: true },
  forgot: { view: ForgotPassword, title: "Forgot password", public: true },
  reset: { view: ResetPassword, title: "Choose a new password", public: true },
  dashboard: { view: Dashboard, title: "Dashboard", nav: { label: "Dashboard", icon: "home", group: "Money" }, tab: "home" },
  monthly: { view: Monthly, title: "Monthly report", nav: { label: "Monthly report", icon: "calendar", group: "Money", feature: "statements" } },
  statements: { view: Statements, title: "Statements", nav: { label: "Statements", icon: "doc", group: "Money", feature: "statements" } },
  planning: { view: Planning, title: "Plan", nav: { label: "Budget plan", icon: "plan", group: "Money" }, tab: "plan" },
  reports: { view: Reports, title: "Reports", nav: { label: "Analysis reports", icon: "bars", group: "Money" } },
  health: { view: Health, title: "Health", nav: { label: "Health", icon: "health", group: "Analysis" } },
  portfolio: { view: Portfolio, title: "Portfolio", nav: { label: "Investment portfolio", icon: "pie", group: "Analysis" } },
  stocks: { view: Stocks, title: "Stocks", nav: { label: "Stocks", icon: "trend", group: "Analysis", feature: "stocks" } },
  credit: { view: Credit, title: "Credit", nav: { label: "Credit", icon: "card", group: "Analysis" }, tab: "credit" },
  chat: { view: Chat, title: "Ask the advisor", nav: { label: "Ask the advisor", icon: "chat", group: "Analysis" }, tab: "ask" },
  household: { view: Household, title: "Household", nav: { label: "Household", icon: "people", group: "More", feature: "household" } },
  protection: { view: Protection, title: "Protection", nav: { label: "Protection", icon: "shield", group: "More", feature: "protection" } },
  reminders: { view: Reminders, title: "Reminders", nav: { label: "Reminders", icon: "bell", group: "More" } },
  profile: { view: Profile, title: "Profile" },
  settings: { view: Settings, title: "Settings" },
  more: { view: More, title: "More" },
};

export const NAV_GROUPS: NavGroup[] = ["Money", "Analysis", "More"];

/** Route keys shown in the sidebar for a group, in ROUTES order. */
export const navKeys = (group: NavGroup) => Object.keys(ROUTES).filter((k) => ROUTES[k].nav?.group === group);

export function go(route: string) { location.hash = "#/" + route; }

export function currentRoute(): string {
  const raw = location.hash.replace(/^#\/?/, "").split("?")[0];
  return raw in ROUTES ? raw : "";
}

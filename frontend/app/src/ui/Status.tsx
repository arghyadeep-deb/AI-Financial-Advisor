import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icons";

export type Status = "ok" | "close" | "warn" | "bad" | "neutral";
const WORDS: Record<Status, string> = { ok: "On track", close: "Close", warn: "Check this", bad: "Needs work", neutral: "Not provided" };

/** An 8px dot. neutral is a hollow ring. Always shown next to a word: use StatusDot, not the bare dot, for meaning. */
export function Dot({ status }: { status: Status }) {
  return <span className={"ui-dot ui-dot-" + status} aria-hidden="true" />;
}

/** Dot plus a word, never a pill. Default words: On track, Close, Check this, Needs work, Not provided. */
export function StatusDot({ status, children, className }: { status: Status; children?: ReactNode; className?: string }) {
  return <span className={"ui-status ui-status-" + status + (className ? " " + className : "")}><Dot status={status} />{children ?? WORDS[status]}</span>;
}

/** The quiet line under a page header: dot, a bold lead ("Partly automatic."), then a short explanation. */
export function StatusLine({ status = "warn", title, children, className }: { status?: Status; title: ReactNode; children?: ReactNode; className?: string }) {
  return (
    <p className={"ui-statusline" + (className ? " " + className : "")} role="status">
      <Dot status={status} />
      <span><strong className={"ui-statusline-title ui-status-" + status}>{title}</strong>{children ? <> {children}</> : null}</span>
    </p>
  );
}

const BANNER_ICON: Record<string, IconName> = { info: "info", warn: "warning", bad: "problem", ok: "done" };

export type BannerProps = {
  kind: "info" | "warn" | "bad" | "ok";
  /** Bold lead word in the status colour: "Note.", "Warning.", "Problem.", "Done." */
  lead?: ReactNode;
  /** At most one link or button, placed at the right. */
  action?: ReactNode;
  children: ReactNode;
  className?: string;
};

/** One short notice. The icon shape differs per kind, so colour is never alone. Neutral info (no blue). */
export function Banner({ kind, lead, action, children, className }: BannerProps) {
  return (
    <div className={"ui-banner ui-banner-" + kind + (className ? " " + className : "")} role={kind === "bad" ? "alert" : "status"}>
      <Icon name={BANNER_ICON[kind]} size={20} className="ui-banner-icon" />
      <span className="ui-banner-text">{lead ? <strong className="ui-banner-lead">{lead}</strong> : null}{lead ? " " : null}{children}</span>
      {action ? <span className="ui-banner-action">{action}</span> : null}
    </div>
  );
}

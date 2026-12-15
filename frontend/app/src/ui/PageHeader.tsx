import type { ReactNode } from "react";

export type PageHeaderProps = {
  /** The one h1 on the screen. Newsreader. */
  title: ReactNode;
  subtitle?: ReactNode;
  /** At most ONE action at the right (the primary action of the view). */
  action?: ReactNode;
  /** The quiet <StatusLine/> under the header text (e.g. "Partly automatic."). */
  status?: ReactNode;
};

export function PageHeader({ title, subtitle, action, status }: PageHeaderProps) {
  return (
    <header className="ui-pagehead">
      <div className="ui-pagehead-row">
        <div className="ui-pagehead-text">
          <h1>{title}</h1>
          {subtitle ? <p className="ui-pagehead-sub">{subtitle}</p> : null}
        </div>
        {action ? <div className="ui-pagehead-action">{action}</div> : null}
      </div>
      {status ? <div className="ui-pagehead-status">{status}</div> : null}
    </header>
  );
}

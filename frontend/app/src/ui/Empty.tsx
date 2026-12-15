import type { ReactNode } from "react";

/** Ledger page with a pencil. Line drawing, 1.5 stroke, uses currentColor tokens through CSS classes. */
export function IllustrationLedger() {
  return (
    <svg className="ui-illo" width="240" height="168" viewBox="0 0 240 168" fill="none" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <rect x="48" y="16" width="128" height="136" rx="6" className="il-ink2" />
      <path d="M64 30h40" className="il-ink2" />
      <path d="M48 44h128" className="il-ink2" />
      <path d="M140 44v108" className="il-rule" />
      <path d="M48 68h128M48 92h128M48 116h128M48 140h128" className="il-rule" />
      <path d="M60 56h36M60 80h28M60 104h44" className="il-mute" />
      <path d="M150 56h14M150 80h10M150 104h16" className="il-mute" />
      <path d="M118 128L123.8 113.8L185.8 51.8L194.2 60.2L132.2 122.2Z" className="il-ink2 il-fill-page" />
      <path d="M123.8 113.8L132.2 122.2M177.3 60.3L185.7 68.7" className="il-ink2" />
      <path d="M118 128L120.6 121.8" className="il-accent" />
    </svg>
  );
}

/** Calendar with a circled date. */
export function IllustrationCalendar() {
  return (
    <svg className="ui-illo" width="240" height="168" viewBox="0 0 240 168" fill="none" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <rect x="52" y="24" width="136" height="124" rx="6" className="il-ink2" />
      <path d="M52 56h136" className="il-ink2" />
      <path d="M84 14v20M156 14v20" className="il-ink2" />
      <path d="M52 82h136M52 108h136" className="il-rule" />
      <path d="M97 56v92M143 56v92" className="il-rule" />
      <path d="M66 70h16M110 70h16M156 70h16" className="il-mute" />
      <path d="M66 96h16M110 96h16M156 96h16" className="il-mute" />
      <path d="M66 122h16M110 122h16" className="il-mute" />
      <circle cx="165" cy="122" r="15" className="il-accent" />
      <path d="M158 122h14" className="il-mute" />
    </svg>
  );
}

/** Apartment block with lit windows left as outlines. */
export function IllustrationApartment() {
  return (
    <svg className="ui-illo" width="240" height="168" viewBox="0 0 240 168" fill="none" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d="M32 152h176" className="il-ink2" />
      <path d="M64 152V32l56-14 56 14v120" className="il-ink2" />
      <path d="M44 152V86h20" className="il-ink2" />
      <path d="M176 152V86h20v66" className="il-ink2" />
      <path d="M84 52h12M110 52h12M136 52h12M84 76h12M110 76h12M136 76h12M84 100h12M136 100h12" className="il-mute" />
      <path d="M52 100h4M52 118h4M184 100h4M184 118h4" className="il-mute" />
      <path d="M108 152v-28a12 12 0 0 1 24 0v28" className="il-accent" />
      <path d="M120 112v40" className="il-rule" />
    </svg>
  );
}

const ILLOS = { ledger: IllustrationLedger, calendar: IllustrationCalendar, apartment: IllustrationApartment } as const;

export type EmptyStateProps = {
  title: ReactNode;
  as?: "h2" | "h3";
  /** One or two short paragraphs: what is missing, what it will do, what to do now. Pass nodes or strings. */
  children?: ReactNode;
  /** Buttons and links. At most one primary. */
  actions?: ReactNode;
  /** A small line illustration. With one, the block is centred; without, left-aligned like the mock. */
  illustration?: keyof typeof ILLOS;
  /** Draw the card border and padding (default true). Set false inside a page area that is already framed. */
  framed?: boolean;
  className?: string;
};

/** Empty and feature-off states: say what is missing, what it will do, and what to do now. */
export function EmptyState({ title, as: H = "h2", children, actions, illustration, framed = true, className }: EmptyStateProps) {
  const Illo = illustration ? ILLOS[illustration] : null;
  return (
    <section className={"ui-empty" + (Illo ? " ui-empty-center" : "") + (framed ? " ui-empty-framed" : "") + (className ? " " + className : "")}>
      {Illo ? <Illo /> : null}
      <H className="ui-empty-title">{title}</H>
      {children ? <div className="ui-empty-text">{children}</div> : null}
      {actions ? <div className="ui-empty-actions">{actions}</div> : null}
    </section>
  );
}

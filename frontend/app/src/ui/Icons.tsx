import { useId, type SVGProps } from "react";

/** Inline stroke icons (24 box, 1.5 stroke). Decorative by default: put the meaning in text or an aria-label on the button. */
export const ICON_PATHS = {
  home: ["M4 11l8-7 8 7v9a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z"],
  calendar: ["M5 5h14v15H5z", "M5 10h14", "M9 3v4", "M15 3v4"],
  doc: ["M7 3h8l4 4v14H7z", "M15 3v4h4", "M10 12h6", "M10 16h6"],
  plan: ["M5 21V4", "M5 4h11l-2 4 2 4H5"],
  bars: ["M4 20h16", "M7 20v-7", "M12 20V6", "M17 20v-10"],
  health: ["M3 12h4l2-5 4 10 2-5h6"],
  pie: ["M12 3a9 9 0 1 0 9 9h-9z", "M15 3.5A9 9 0 0 1 20.5 9H15z"],
  trend: ["M3 17l6-6 4 4 8-8", "M15 7h6v6"],
  card: ["M3 6h18v12H3z", "M3 10h18", "M7 15h3"],
  chat: ["M4 5h16v11H9l-5 4z"],
  people: ["M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6z", "M3 20c0-3 3-5 6-5s6 2 6 5", "M17 11a2.5 2.5 0 1 0 0-5", "M17 15c2.5 0 4 1.7 4 4"],
  shield: ["M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"],
  bell: ["M6 16V11a6 6 0 0 1 12 0v5l2 2H4z", "M10 21h4"],
  more: ["M5 12h.01", "M12 12h.01", "M19 12h.01"],
  user: ["M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8z", "M4 21c1-4 4-6 8-6s7 2 8 6"],
  gear: ["M10 2.7h4l.6 2.6 1.8 1 2.5-.9 2 3.4-2 1.8v2.8l2 1.8-2 3.4-2.5-.9-1.8 1-.6 2.6h-4l-.6-2.6-1.8-1-2.5.9-2-3.4 2-1.8v-2.8l-2-1.8 2-3.4 2.5.9 1.8-1z", "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z"],
  moon: ["M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"],
  sun: ["M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z", "M12 2v2", "M12 20v2", "M4.9 4.9l1.4 1.4", "M17.7 17.7l1.4 1.4", "M2 12h2", "M20 12h2", "M4.9 19.1l1.4-1.4", "M17.7 6.3l1.4-1.4"],
  menu: ["M4 7h16", "M4 12h16", "M4 17h16"],
  close: ["M6 6l12 12", "M18 6L6 18"],
  logout: ["M10 4H5v16h5", "M15 8l4 4-4 4", "M19 12H9"],
  check: ["M4.5 12.5l5 5 10-11"],
  info: ["M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 1 0 0-17z", "M12 11v5.5", "M12 7.8v.01"],
  warning: ["M12 3.5L21 19.5H3z", "M12 10v4.5", "M12 17v.01"],
  problem: ["M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 1 0 0-17z", "M9 9l6 6", "M15 9l-6 6"],
  done: ["M12 3.5a8.5 8.5 0 1 0 0 17 8.5 8.5 0 1 0 0-17z", "M8.2 12.2l2.7 2.7 5-5.6"],
  arrow: ["M4 12h16", "M14 6l6 6-6 6"],
  chevron: ["M6 9l6 6 6-6"],
  upload: ["M12 16V4", "M7 9l5-5 5 5", "M5 20h14"],
  plus: ["M12 5v14", "M5 12h14"],
} as const;

export type IconName = keyof typeof ICON_PATHS;

export function Icon({ name, size = 16, ...rest }: { name: IconName; size?: number } & Omit<SVGProps<SVGSVGElement>, "name">) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...rest}>
      {ICON_PATHS[name].map((d) => <path key={d} d={d} />)}
    </svg>
  );
}

/** The Advisor mark: a ledger square, one rule, a terracotta lower third. */
export function BrandMark({ size = 20 }: { size?: number }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" fill="none" aria-hidden="true" focusable="false" className="ui-mark">
      <defs><clipPath id={"mark" + id}><rect x="2" y="2" width="16" height="16" rx="5" /></clipPath></defs>
      <rect x="2" y="13" width="16" height="5" className="ui-mark-fill" clipPath={`url(#mark${id})`} />
      <rect x="2.75" y="2.75" width="14.5" height="14.5" rx="4.5" className="ui-mark-line" strokeWidth="1.5" />
      <path d="M2.75 8.5h14.5" className="ui-mark-line" strokeWidth="1.5" />
    </svg>
  );
}

/** Small spinner used by loading buttons and the step list. Static under reduced motion. */
export function Spinner({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" fill="none" aria-hidden="true" focusable="false" className="ui-spinner">
      <circle cx="8" cy="8" r="6" stroke="currentColor" strokeOpacity="0.3" strokeWidth="1.5" />
      <path d="M8 2a6 6 0 0 1 6 6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

import { formatDate } from "../../format";

/** Backend timestamps are UTC; some arrive without a zone mark. */
function parse(iso: unknown): Date | null {
  if (!iso) return null;
  const s = String(iso);
  const d = new Date(/[zZ]|[+-]\d{2}:?\d{2}$/.test(s) ? s : s + "Z");
  return Number.isNaN(d.getTime()) ? null : d;
}

/** "8 Nov 2026" in the viewer's time zone. */
export function whenDate(iso: unknown): string {
  const d = parse(iso);
  return d ? formatDate(d) : iso ? String(iso) : "—";
}

/** "8 Nov 2026, 3:45 pm" in the viewer's time zone. */
export function whenText(iso: unknown): string {
  const d = parse(iso);
  if (!d) return iso ? String(iso) : "—";
  const h = d.getHours();
  const m = String(d.getMinutes()).padStart(2, "0");
  return `${formatDate(d)}, ${h % 12 === 0 ? 12 : h % 12}:${m} ${h < 12 ? "am" : "pm"}`;
}

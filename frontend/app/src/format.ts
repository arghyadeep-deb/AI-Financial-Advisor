// One place for number and date text. Indian grouping, whole rupees, a real minus sign, dates like "8 Nov 2026".
// Use these everywhere; never call toLocaleString or Intl directly in a view.
export const MINUS = "\u2212";
const whole = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const paiseFmt = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const isMissing = (v: unknown) => v === null || v === undefined || v === "" || Number.isNaN(Number(v));

/** Trim trailing zeros of a fixed-decimal string: "3.90" -> "3.9", "37.0" -> "37". */
const trim = (s: string) => (s.includes(".") ? s.replace(/0+$/, "").replace(/\.$/, "") : s);

/** Compact rupees for charts and projections: 3700000 -> "₹37 L", 9890000 -> "₹98.9 L", 38900000 -> "₹3.89 Cr". Below a lakh: whole rupees. */
export function compactInr(n: unknown): string {
  if (isMissing(n)) return "\u2014";
  const v = Number(n);
  const a = Math.abs(v);
  const sign = v < 0 && Math.round(a) !== 0 ? MINUS : "";
  if (a >= 1e7) return `${sign}\u20B9${trim((a / 1e7).toFixed(a >= 1e9 ? 0 : 2))} Cr`;
  if (a >= 1e5) return `${sign}\u20B9${trim((a / 1e5).toFixed(1))} L`;
  return `${sign}\u20B9${whole.format(Math.round(a))}`;
}

/** formatINR(43200) -> "₹43,200"; formatINR(-500) -> "−₹500"; formatINR(1234.5, {paise:true}) -> "₹1,234.50";
 *  formatINR(9890000, {compact:true}) -> "₹98.9 L". Missing -> "—". */
export function formatINR(rupees: unknown, opts: { paise?: boolean; compact?: boolean } = {}): string {
  if (isMissing(rupees)) return "\u2014";
  if (opts.compact) return compactInr(rupees);
  const v = Number(rupees);
  const f = opts.paise ? paiseFmt : whole;
  const body = f.format(Math.abs(opts.paise ? v : Math.round(v)));
  const neg = v < 0 && Number(body.replace(/[^\d]/g, "")) !== 0;
  return (neg ? MINUS : "") + "\u20B9" + body;
}

/** The API sends integer paise in many fields (…_paise). formatPaise(4320000) -> "₹43,200". Same options as formatINR. */
export function formatPaise(paise: unknown, opts: { paise?: boolean; compact?: boolean } = {}): string {
  if (isMissing(paise)) return "\u2014";
  return formatINR(Number(paise) / 100, opts);
}

/** Exact paise text with no floating point. Accepts a safe-integer number or a bigint; anything else (null, undefined, a float, a string)
 *  shows `missing` (default "unknown"), never zero.
 *  decimals "always": ₹1,234.56 / ₹0.05 (default). "auto": paise only when there are some, ₹1,234 / ₹1,234.56.
 *  "none": whole rupees, rounded half away from zero, for headline figures: ₹1,235. Negatives get a real minus sign. */
export function formatPaiseExact(paise: unknown, opts: { decimals?: "always" | "auto" | "none"; missing?: string } = {}): string {
  let n: bigint;
  if (typeof paise === "bigint") n = paise;
  else if (typeof paise === "number" && Number.isSafeInteger(paise)) n = BigInt(paise);
  else return opts.missing ?? "unknown";
  const abs = n < 0n ? -n : n;
  const mode = opts.decimals ?? "always";
  const rupees = mode === "none" ? (abs + 50n) / 100n : abs / 100n;
  const withPaise = mode === "always" || (mode === "auto" && abs % 100n !== 0n);
  const text = groupIndian(String(rupees)) + (withPaise ? "." + String(abs % 100n).padStart(2, "0") : "");
  return (n < 0n ? MINUS : "") + "₹" + text;
}

/** formatPercent(48) -> "48%"; formatPercent(6.24, {digits:1}) -> "6.2%"; formatPercent(0.48, {ratio:true}) -> "48%". Negatives use the real minus sign. */
export function formatPercent(value: unknown, opts: { digits?: number; ratio?: boolean } = {}): string {
  if (isMissing(value)) return "\u2014";
  const digits = opts.digits ?? 0;
  const v = Number(value) * (opts.ratio ? 100 : 1);
  const body = new Intl.NumberFormat("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(Math.abs(v));
  const neg = v < 0 && Number(body.replace(/[^\d]/g, "")) !== 0;
  return (neg ? MINUS : "") + body + "%";
}

/** A plain number with Indian grouping and a real minus: formatNumber(1234567) -> "12,34,567"; formatNumber(6, 1) -> "6.0". */
export function formatNumber(value: unknown, digits = 0): string {
  if (isMissing(value)) return "\u2014";
  const v = Number(value);
  const body = new Intl.NumberFormat("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(Math.abs(v));
  const neg = v < 0 && Number(body.replace(/[^\d]/g, "")) !== 0;
  return (neg ? MINUS : "") + body;
}

/** Class for a figure whose text is long, so a large amount shrinks to fit on one line instead of breaking in the middle of the number.
 *  The CSS rule behind it (ui.css) multiplies the figure's own font size. Short text and non-text values get no class. */
export function fitClass(text: unknown): string {
  const n = typeof text === "string" || typeof text === "number" ? String(text).length : 0;
  return n >= 18 ? "fit-4" : n >= 15 ? "fit-3" : n >= 13 ? "fit-2" : n >= 11 ? "fit-1" : "";
}

/** Regroup a digit string the Indian way: "68921894" -> "6,89,21,894". */
export function groupIndian(digits: string): string {
  if (digits.length <= 3) return digits;
  const last3 = digits.slice(-3);
  const rest = digits.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  return rest + "," + last3;
}

/** "₹1,00,000" or "1,00,000.50" -> 100000.5; blank or unreadable -> null. */
export function parseINR(text: unknown): number | null {
  const t = String(text ?? "").replace(/[\u20B9,\s]/g, "").replace(MINUS, "-");
  if (!t || !/^-?\d*\.?\d*$/.test(t) || t === "-" || t === ".") return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : null;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** formatDate("2026-11-08") or a Date or an ISO timestamp -> "8 Nov 2026". Unreadable input is returned as given, or "—" when empty. */
/** The one timezone for user-facing dates. Matches backend/core/india_date.py. */
export const IST = "Asia/Kolkata";

export function formatDate(input: unknown): string {
  if (input === null || input === undefined || input === "") return "—";
  let y: number, m: number, d: number;
  if (typeof input === "string" && /^\d{4}-\d{2}-\d{2}$/.test(input)) {
    [y, m, d] = input.split("-").map(Number); m -= 1;
  } else {
    const dt = input instanceof Date ? input : new Date(input as string | number);
    if (Number.isNaN(dt.getTime())) return String(input);
    // Every user-facing date is India's calendar date (Asia/Kolkata), never the browser's or UTC's.
    const parts = new Intl.DateTimeFormat("en-CA", { timeZone: IST, year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(dt);
    y = Number(parts.find((p) => p.type === "year")?.value); m = Number(parts.find((p) => p.type === "month")?.value) - 1; d = Number(parts.find((p) => p.type === "day")?.value);
  }
  return `${d} ${MONTHS[m]} ${y}`;
}

/** "₹22,666.67" -> "₹22667" (regrouped by the next step). Amounts under ₹100 and "₹3.12 lakh"-style figures keep their decimals. */
function roundRupeesInText(s: string): string {
  return s.replace(/₹(\d{1,3}(?:,\d{2,3})+|\d+)\.(\d{1,2})(?!\d)(?!\s?(?:lakhs?|crores?|cr|l|k)\b)/gi, (m, whole: string, frac: string) => {
    const value = Number(whole.replace(/,/g, "") + "." + frac);
    if (!Number.isFinite(value) || value < 100) return m;
    return "₹" + Math.round(value);
  });
}

/** Model and rule text: "Rs 43,200" / "Rs. 43200" -> "₹43,200", Western-grouped "₹272,000" -> "₹2,72,000" and "₹68,921,894" -> "₹6,89,21,894", and paise dropped from amounts of ₹100 or more ("₹22,666.67" -> "₹22,667"). */
export function indianizeText(s: string): string {
  return roundRupeesInText(String(s).replace(/\b[Rr][Ss]\.?\s?(?=\d)/g, "₹"))
    .replace(/₹(\d+)(?!\d|,\d)/g, (m, d: string) => (d.length > 3 ? "₹" + groupIndian(d) : m))
    .replace(/₹(\d{1,3}(?:,\d{3})+)(?!\d|,\d)/g, (_m, g: string) => "₹" + groupIndian(g.replace(/,/g, "")));
}

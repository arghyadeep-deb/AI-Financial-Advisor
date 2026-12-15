import type { ReactNode } from "react";
import { Banner } from "../../ui";
import { formatPaiseExact } from "../../format";
import type { ApiResult } from "../../lib";

/** A typed rupee amount as whole paise, without floating point. null when it is not an amount. */
export function rupeesToPaise(text: string): number | null {
  const m = /^(\d{1,13})(?:\.(\d{1,2}))?$/.exec(text.replace(/,/g, "").trim());
  if (!m) return null;
  const paise = Number(m[1]) * 100 + Number((m[2] ?? "").padEnd(2, "0"));
  return Number.isSafeInteger(paise) ? paise : null;
}

/** Stored paise back into the text of a rupee box. Blank when unknown. */
export function paiseToRupees(paise: unknown): string {
  if (typeof paise !== "number" || !Number.isSafeInteger(paise) || paise < 0) return "";
  const rest = paise % 100;
  return String((paise - rest) / 100) + (rest ? "." + String(rest).padStart(2, "0") : "");
}

export const badAmount = "Enter the amount in rupees, with up to two decimal places.";

/** Paise as exact rupees and paise ("₹1,234.56"). Missing or non-integer is "unknown", never a guess. */
export function paiseText(p: unknown): string {
  return formatPaiseExact(p);
}

export const isUnavailable = (r: { status: number }) => r.status === 404 || r.status === 503;

/** The one failure notice for these pilot screens. 404/503 means switched off, missing or not shared. */
export function failureBanner(r: ApiResult): ReactNode {
  if (isUnavailable(r)) return <Banner kind="info">This feature is not available yet, or the resource is missing or not shared with you.</Banner>;
  return <Banner kind="bad">{r.status === 409 ? "This changed since you opened it, and your typing is kept. Reload this page to see the latest version, then try again. " + r.error : r.error}</Banner>;
}

/** A fresh idempotency key. */
export function newKey(): string {
  const a = new Uint8Array(12);
  crypto.getRandomValues(a);
  return Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
}

export const adultLabel = "I declare that I am at least 18 years old (Advisor does not check this)";

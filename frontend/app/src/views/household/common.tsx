import type { ReactNode } from "react";
import { Banner } from "../../ui";
import { formatPaise } from "../../format";
import type { ApiResult } from "../../lib";

/** Paise as exact rupees and paise ("₹1,234.56"). Missing or non-integer is "unknown", never a guess. */
export function paiseText(p: unknown): string {
  if (p === null || p === undefined || !Number.isInteger(p)) return "unknown";
  return formatPaise(p, { paise: true });
}

export const isUnavailable = (r: { status: number }) => r.status === 404 || r.status === 503;

/** The one failure notice for these pilot screens. 404/503 means switched off, missing or not shared. */
export function failureBanner(r: ApiResult): ReactNode {
  if (isUnavailable(r)) return <Banner kind="info">This feature is not available yet, or the resource is missing or not shared with you.</Banner>;
  return <Banner kind="bad">{r.status === 409 ? "Conflict: your input is preserved. Reload this screen to review the latest revision before retrying. " + r.error : r.error}</Banner>;
}

/** A fresh idempotency key. */
export function newKey(): string {
  const a = new Uint8Array(12);
  crypto.getRandomValues(a);
  return Array.from(a, (b) => b.toString(16).padStart(2, "0")).join("");
}

export const adultLabel = "I declare that I am at least 18 years old (UNVERIFIED)";

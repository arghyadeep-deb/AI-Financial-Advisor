import { useRef } from "react";
import { api } from "../../lib";
import { toast } from "../../ui";
import { ActionCard, type Def } from "./ActionCard";
import { newKey } from "./common";

export type Observation = Record<string, any>;
export type Book = { revision: number; data: { observations: Observation[] }; snapshot: any };

const shareText = (item?: Observation) => item?.share_percent ?? (item?.share_bps == null ? "" : String(Math.floor(item.share_bps / 100)) + "." + String(item.share_bps % 100).padStart(2, "0"));

/** Add or edit one observation. It keeps the revision and list it was opened with, so a stale save is a conflict that keeps the input. */
export function ObservationEditor({ book, item, ordinal, onSaved }: { book: Book; item?: Observation; ordinal?: number; onSaved: (ordinal: number | null) => void | Promise<void> }) {
  const base = useRef({ revision: book.revision, observations: book.data.observations });
  const pending = useRef<{ signature: string; key: string } | null>(null);
  const defs: Def[] = [
    { key: "reference", label: "Account / holding reference", initial: item?.reference },
    { key: "kind", label: "Asset or liability", type: ["asset", "liability"], names: { asset: "Asset (something you own)", liability: "Liability (something you owe)" }, initial: item?.kind || "asset" },
    { key: "value_paise", label: "Whole observed value (₹)", type: "money", initial: item?.value_paise },
    { key: "share_percent", label: "Exact ownership percentage", initial: shareText(item) },
    { key: "valued_on", label: "Valuation date", type: "date", initial: item?.valued_on },
    { key: "liquidity", label: "Liquidity", type: ["unknown", "liquid", "illiquid"], names: { unknown: "Not sure", liquid: "Easy to turn into cash", illiquid: "Hard to turn into cash" }, initial: item?.liquidity || "unknown" },
    { key: "reason", label: "Reason for inventory change" },
  ];
  return (
    <ActionCard
      title={item ? "Save observation " + item.reference : "Add observation"}
      defs={defs}
      onSubmit={async (values) => {
        const { reason, ...observation } = values;
        const observations = [...base.current.observations];
        observation.source = "user_declared";
        if (item && ordinal !== undefined) observations[ordinal] = observation; else observations.push(observation);
        const signature = JSON.stringify([observations, reason]);
        if (!pending.current || pending.current.signature !== signature) pending.current = { signature, key: newKey() };
        return api("/networth", { method: "POST", body: { expected_revision: base.current.revision, reason, idempotency_key: pending.current.key, data: { observations, coverage: "partial" } } });
      }}
      onSuccess={async () => { toast("Inventory saved."); await onSaved(item && ordinal !== undefined ? ordinal : null); }}
    />
  );
}

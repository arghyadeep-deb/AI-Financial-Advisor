import { useState, type FormEvent, type ReactNode } from "react";
import type { ApiResult } from "../../lib";
import { Banner, Button, Card, Checkbox, Field, Select, TextInput } from "../../ui";
import { badAmount, failureBanner, isUnavailable, paiseToRupees, rupeesToPaise } from "./common";

export type FieldType = "text" | "number" | "money" | "checkbox" | "date" | "password" | string[];
export type Def = { key: string; label: string; type?: FieldType; initial?: unknown; hint?: string; names?: Record<string, string> };
export type Values = Record<string, any>;
export type Control = { set: (key: string, value: unknown) => void };

function initialOf(d: Def): unknown {
  if (d.type === "checkbox") return !!d.initial;
  if (Array.isArray(d.type)) return d.initial === undefined || d.initial === null || d.initial === "" ? d.type[0] : d.initial;
  if (d.type === "money") return paiseToRupees(d.initial);
  return d.initial === undefined || d.initial === null ? "" : d.initial;
}

/** One request, one form. The inputs are never cleared by a failed request, including conflicts and lost responses. */
export function ActionCard({ title, defs, submitLabel, onSubmit, onSuccess, lead, as, children }: {
  title: string; defs: Def[]; submitLabel?: string; lead?: ReactNode; as?: "h2" | "h3"; children?: ReactNode;
  onSubmit: (values: Values) => Promise<ApiResult>;
  onSuccess?: (data: any, ctl: Control) => void | Promise<void>;
}) {
  const [values, setValues] = useState<Values>(() => Object.fromEntries(defs.map((d) => [d.key, initialOf(d)])));
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<ReactNode>(null);
  const set = (key: string, value: unknown) => setValues((v) => ({ ...v, [key]: value }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    const out: Values = {};
    for (const d of defs) {
      const v = values[d.key];
      if (d.type === "checkbox") out[d.key] = !!v;
      else if (d.type === "number") out[d.key] = v === "" ? null : Number(v);
      else if (d.type === "money") {
        const text = String(v ?? "").trim();
        out[d.key] = text === "" ? null : rupeesToPaise(text);
        if (text !== "" && out[d.key] === null) { setMsg(<Banner kind="bad">{d.label + ": " + badAmount}</Banner>); return; }
      }
      else out[d.key] = String(v ?? "").trim();
    }
    setBusy(true);
    try {
      const r = await onSubmit(out);
      if (r.ok) {
        setMsg(<Banner kind="ok">Saved.</Banner>);
        if (onSuccess) await onSuccess(r.data, { set });
      } else {
        setMsg(isUnavailable(r) ? <Banner kind="info">Not available yet, or this resource is missing or not shared with you.</Banner> : failureBanner(r));
      }
    } finally { setBusy(false); }
  }

  return (
    <Card title={title} as={as}>
      <form className="hh-form" onSubmit={submit} noValidate>
        {lead}
        {defs.map((d) => {
          if (d.type === "checkbox") return <Checkbox key={d.key} label={d.label} checked={!!values[d.key]} onChange={(e) => set(d.key, e.target.checked)} />;
          return (
            <Field key={d.key} label={d.label} hint={d.hint}>
              {Array.isArray(d.type)
                ? <Select options={d.type.map((o) => ({ value: o, label: d.names?.[o] ?? o }))} value={String(values[d.key])} onChange={(e) => set(d.key, e.target.value)} />
                : <TextInput type={d.type === "money" ? "text" : d.type ?? "text"} {...(d.type === "money" ? { inputMode: "decimal" as const } : {})} {...(d.type === "number" ? { step: 1, min: 0 } : {})} value={String(values[d.key] ?? "")} onChange={(e) => set(d.key, e.target.value)} />}
            </Field>
          );
        })}
        {children}
        <div aria-live="polite" className="hh-msg">{msg}</div>
        <div><Button variant="primary" type="submit" loading={busy} loadingLabel="Saving…">{submitLabel ?? title}</Button></div>
      </form>
    </Card>
  );
}

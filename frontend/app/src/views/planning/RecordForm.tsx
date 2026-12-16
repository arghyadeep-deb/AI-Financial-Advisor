import { useRef, useState, type FormEvent } from "react";
import { api } from "../../lib";
import { Banner, Button, Checkbox, Field, MoneyInput, Select, TextInput } from "../../ui";
import { categoryLabel, focusFirst, fromPaise, newKey, toPaise } from "../money/common";
import { DEFS, SINGULAR, type Def, type Kind } from "./defs";

export type Row = { id: string; revision: number; created_at?: string; data: any };
export type Lists = { accounts: { id: string; label: string }[]; obligations: { id: string; label: string }[] };

type Vals = Record<string, string | number | boolean | null>;
type Line = { category: string; amount: number | null };
const CATEGORIES = ["groceries", "housing", "utilities", "transport", "food", "health", "education", "entertainment", "shopping", "other"];

export function failure(r: { status: number; error: string | null }, kind?: Kind) {
  if (kind === "goals" && r.status === 404) return <Banner kind="bad">We could not save this goal because the account you chose was not found. Pick an account from the list, or leave the account blank. Your other entries are kept.</Banner>;
  if ([404, 503].includes(r.status)) return <Banner kind="info">This feature is not available yet, or the resource is missing or not shared with you.</Banner>;
  return <Banner kind="bad">{r.status === 409 ? "Conflict: your input is preserved. Reload this screen to review the latest version before retrying. " + (r.error ?? "") : r.error}</Banner>;
}

function initial(defs: Def[], data: any): Vals {
  const v: Vals = { archived: !!data.archived };
  for (const d of defs) {
    const raw = data[d.key];
    if (d.ctl === "check") v[d.key] = !!raw;
    else if (d.ctl === "money") v[d.key] = raw === undefined || raw === null ? (d.fallback !== undefined ? d.fallback / 100 : null) : fromPaise(raw);
    else if (d.ctl === "int") v[d.key] = raw === undefined || raw === null ? (d.fallback !== undefined ? String(d.fallback) : "") : String(raw);
    else if (d.ctl === "optint") v[d.key] = raw === undefined || raw === null ? "" : String(raw);
    else if (d.ctl === "select") v[d.key] = raw ?? d.options![0].value;
    else v[d.key] = raw ?? "";
  }
  return v;
}

export function RecordForm({ kind, row, lists, onSaved, lead }: { kind: Kind; row: Row | null; lists: Lists; onSaved: (r: Row) => void; lead?: boolean }) {
  const data = row?.data || {};
  const prefix = kind + "-" + (row?.id || "new");
  const defs = DEFS[kind];
  const blank = () => initial(defs, data);
  const blankLines = (): Line[] => Object.entries<any>(data.lines || { groceries: null }).map(([category, p]) => ({ category, amount: fromPaise(p) }));
  const [vals, setVals] = useState<Vals>(blank);
  const [lines, setLines] = useState<Line[]>(blankLines);
  const [reason, setReason] = useState("");
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<React.ReactNode>(null);
  const [busy, setBusy] = useState(false);
  const pending = useRef<{ signature: string; key: string } | null>(null);
  const set = (k: string, v: string | number | boolean | null) => setVals((s) => ({ ...s, [k]: v }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    const errors: Record<string, string> = {};
    const next: any = { ...data };
    for (const d of defs) {
      const id = prefix + d.key, v = vals[d.key];
      if (d.ctl === "check") next[d.key] = !!v;
      else if (d.ctl === "money") {
        const p = toPaise(v as number | null);
        if (p === null) { if (d.fallback !== undefined) next[d.key] = d.fallback; else errors[id] = "Enter an amount."; } else next[d.key] = p;
      } else if (d.ctl === "int" || d.ctl === "optint") {
        const t = String(v).trim();
        if (t === "") { if (d.ctl === "optint") next[d.key] = null; else if (d.fallback !== undefined) next[d.key] = d.fallback; else errors[id] = "Enter a whole number."; }
        else if (!/^\d+$/.test(t)) errors[id] = "Use whole numbers only.";
        else next[d.key] = Number(t);
      } else if (d.ctl === "account") {
        const t = String(v ?? "").trim();
        next[d.key] = t || null;
      } else {
        const t = String(v).trim();
        if (!t) errors[id] = d.ctl === "date" || d.ctl === "month" ? "Choose a date." : "This is required.";
        next[d.key] = t;
      }
    }
    next.archived = !!vals.archived;
    if (kind === "budgets") {
      const out: Record<string, number | null> = {};
      lines.forEach((l, i) => {
        const cat = l.category.trim();
        if (!cat) errors[prefix + "category" + i] = "Name this category.";
        else if (Object.hasOwn(out, cat)) { setMsg(<Banner kind="bad">Each category must be unique.</Banner>); errors[prefix + "category" + i] = "Already used."; }
        out[cat] = toPaise(l.amount);
        if (l.amount === null) errors[prefix + "amount" + i] = "Enter an amount.";
      });
      next.lines = out;
    }
    if ((row || kind !== "budgets") && !reason.trim()) errors[prefix + "reason"] = "Say why, in a few words.";
    setErrs(errors);
    if (Object.keys(errors).length) {
      setMsg((m: React.ReactNode) => m ?? <Banner kind="bad">Some fields need another look. They are marked below.</Banner>);
      focusFirst([Object.keys(errors)[0]]);
      return;
    }
    // An exact retry keeps the operation key after a lost response; changed inputs get a new key.
    const savedReason = row || kind !== "budgets" ? reason : "Created";
    const signature = JSON.stringify([next, savedReason]);
    if (!pending.current || pending.current.signature !== signature) pending.current = { signature, key: newKey() };
    setBusy(true);
    const r = await api("/" + kind + (row ? "/" + encodeURIComponent(row.id) : ""), {
      method: row ? "PUT" : "POST", body: { data: next, expected_revision: row?.revision || 0, idempotency_key: pending.current.key, reason: savedReason },
    });
    setBusy(false);
    if (r.ok) {
      if (!row) { setVals(blank()); setLines(blankLines()); setReason(""); pending.current = null; }
      onSaved(r.data);
    } else setMsg(failure(r, kind));
  }

  const lookup = (d: Def) => (d.list === "accounts" ? lists.accounts : d.list === "obligations" ? lists.obligations : null);

  return (
    <form className="mn-form" onSubmit={submit} noValidate aria-label={(row ? "Edit " : "New ") + SINGULAR[kind]}>
      <div className="mn-grid">
        {defs.filter((d) => d.ctl !== "check").map((d) => {
          const id = prefix + d.key, opts = lookup(d);
          return (
            <Field key={d.key} label={d.label} id={id} hint={d.hint} error={errs[id]}>
              {d.ctl === "account" ? <Select options={[{ value: "", label: lists.accounts.length ? "No account (optional)" : "No statement accounts yet (optional)" }, ...(vals[d.key] && !lists.accounts.some((a) => a.id === vals[d.key]) ? [{ value: String(vals[d.key]), label: "Account no longer available" }] : []), ...lists.accounts.map((a) => ({ value: a.id, label: a.label }))]} value={String(vals[d.key] ?? "")} onChange={(e) => set(d.key, e.target.value)} />
                : d.ctl === "money" ? <MoneyInput decimals value={vals[d.key] as number | null} onChange={(v) => set(d.key, v)} />
                : d.ctl === "select" ? <Select options={d.options} value={String(vals[d.key])} onChange={(e) => set(d.key, e.target.value)} />
                : <TextInput type={d.ctl === "month" ? "month" : d.ctl === "date" ? "date" : "text"}
                    inputMode={d.ctl === "int" || d.ctl === "optint" ? "numeric" : undefined} list={opts ? id + "-dl" : undefined} autoComplete="off"
                    value={String(vals[d.key])} onChange={(e) => set(d.key, e.target.value)} />}
              {opts ? <datalist id={id + "-dl"}>{opts.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</datalist> : null}
            </Field>
          );
        })}
      </div>
      {kind === "budgets" ? (
        <div className="mn-stack">
          {lines.map((l, i) => (
            <div className="mn-grid" key={i}>
              <Field label="Budget category" id={prefix + "category" + i} error={errs[prefix + "category" + i]}>
                <Select options={[...(!CATEGORIES.includes(l.category) && l.category ? [l.category] : []), ...CATEGORIES].map((value) => ({ value, label: categoryLabel(value) }))} value={l.category} onChange={(e) => setLines((s) => s.map((x, j) => (j === i ? { ...x, category: e.target.value } : x)))} />
              </Field>
              <Field label="Allocation" id={prefix + "amount" + i} error={errs[prefix + "amount" + i]}>
                <MoneyInput decimals value={l.amount} onChange={(v) => setLines((s) => s.map((x, j) => (j === i ? { ...x, amount: v } : x)))} />
              </Field>
              {lines.length > 1 ? <div><Button size="sm" variant="ghost" onClick={() => setLines((s) => s.filter((_, j) => j !== i))}>Remove category</Button></div> : null}
            </div>
          ))}
          <div><Button size="sm" onClick={() => setLines((s) => [...s, { category: "other", amount: null }])}>Add category</Button></div>
        </div>
      ) : null}
      <div className="mn-stack-sm">
        {defs.filter((d) => d.ctl === "check").map((d) => (
          <Checkbox key={d.key} id={prefix + d.key} label={d.label} checked={!!vals[d.key]} onChange={(e) => set(d.key, e.target.checked)} />
        ))}
        {row || kind !== "budgets" ? <Checkbox id={prefix + "archived"} label="Archived" checked={!!vals.archived} onChange={(e) => set("archived", e.target.checked)} /> : null}
      </div>
      {row || kind !== "budgets" ? <Field label={row ? "Why are you changing this?" : "Why are you adding this?"} id={prefix + "reason"} hint="Kept with the item's history so you can see why it changed." error={errs[prefix + "reason"]}>
        <TextInput maxLength={200} autoComplete="off" value={reason} onChange={(e) => setReason(e.target.value)} />
      </Field> : null}
      <div aria-live="polite">{msg}</div>
      <div className="mn-actions">
        <Button type="submit" variant={row || lead ? "primary" : "secondary"} loading={busy} loadingLabel="Saving…">{row ? "Save changes" : "Create " + SINGULAR[kind]}</Button>
      </div>
    </form>
  );
}

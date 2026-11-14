import { createContext, type AriaAttributes, forwardRef, useContext, useEffect, useId, useLayoutEffect, useRef, useState,
  type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { Icon } from "./Icons";
import { groupIndian, parseINR } from "../format";

type FieldCtx = { id: string; describedBy?: string; invalid: boolean; required: boolean };
const Ctx = createContext<FieldCtx | null>(null);

/** Merge Field wiring (id, aria-describedby, aria-invalid) into a control's own props. */
function wire<P extends { id?: string; "aria-describedby"?: string; "aria-invalid"?: AriaAttributes["aria-invalid"] }>(ctx: FieldCtx | null, p: P) {
  return {
    id: p.id ?? ctx?.id,
    "aria-describedby": [p["aria-describedby"], ctx?.describedBy].filter(Boolean).join(" ") || undefined,
    "aria-invalid": p["aria-invalid"] ?? (ctx?.invalid ? true : undefined),
  };
}

export type FieldProps = {
  label: ReactNode;
  /** Quiet help under the control. */
  hint?: ReactNode;
  /** Error text: names the problem and the fix. Setting it marks the control invalid. */
  error?: ReactNode;
  /** Appends "(optional)" to the label. Required fields are not starred; say so in the hint if it matters. */
  optional?: boolean;
  required?: boolean;
  /** The id given to the control. Pass it when a test or script needs a stable id (e.g. "monthly_income"). */
  id?: string;
  className?: string;
  children: ReactNode;
};

/** Label above the control, hint and error below it. Wrap exactly one control (TextInput, MoneyInput, Select, Textarea). */
export function Field({ label, hint, error, optional, required, id, className, children }: FieldProps) {
  const auto = useId();
  const fid = id ?? "f" + auto.replace(/:/g, "");
  const hintId = hint ? fid + "-hint" : undefined;
  const errId = error ? fid + "-err" : undefined;
  const ctx: FieldCtx = { id: fid, describedBy: [errId, hintId].filter(Boolean).join(" ") || undefined, invalid: !!error, required: !!required };
  return (
    <div className={"ui-field" + (className ? " " + className : "")}>
      <label className="ui-label" htmlFor={fid}>{label}{optional ? <span className="ui-optional"> (optional)</span> : null}</label>
      <Ctx.Provider value={ctx}>{children}</Ctx.Provider>
      {hint ? <div className="ui-hint" id={hintId}>{hint}</div> : null}
      <div className="ui-error" id={errId} aria-live="polite">
        {error ? <><Icon name="problem" size={16} className="ui-error-icon" /><span>{error}</span></> : null}
      </div>
    </div>
  );
}

export const TextInput = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function TextInput({ className, ...p }, ref) {
  const ctx = useContext(Ctx);
  return <input ref={ref} type="text" required={ctx?.required || p.required} {...p} {...wire(ctx, p)} className={"ui-input" + (className ? " " + className : "")} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...p }, ref) {
  const ctx = useContext(Ctx);
  return <textarea ref={ref} {...p} {...wire(ctx, p)} className={"ui-input ui-textarea" + (className ? " " + className : "")} />;
});

export type SelectProps = SelectHTMLAttributes<HTMLSelectElement> & { options?: { value: string | number; label: string; disabled?: boolean }[] };
/** Native select with a drawn chevron. Pass `options`, or <option> children. */
export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select({ options, className, children, ...p }, ref) {
  const ctx = useContext(Ctx);
  return (
    <div className="ui-select">
      <select ref={ref} {...p} {...wire(ctx, p)} className={"ui-input" + (className ? " " + className : "")}>
        {options ? options.map((o) => <option key={o.value} value={o.value} disabled={o.disabled}>{o.label}</option>) : children}
      </select>
      <Icon name="chevron" size={16} className="ui-select-chevron" />
    </div>
  );
});

export type CheckboxProps = Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "children"> & { label: ReactNode; hint?: ReactNode };
/** 20px checkbox with its label inside a 44px row. */
export const Checkbox = forwardRef<HTMLInputElement, CheckboxProps>(function Checkbox({ label, hint, className, id, ...p }, ref) {
  const auto = useId();
  const cid = id ?? "c" + auto.replace(/:/g, "");
  return (
    <div className={"ui-check-wrap" + (className ? " " + className : "")}>
      <label className="ui-check" htmlFor={cid}>
        <input ref={ref} id={cid} type="checkbox" aria-describedby={hint ? cid + "-hint" : undefined} {...p} />
        <span>{label}</span>
      </label>
      {hint ? <div className="ui-hint ui-check-hint" id={cid + "-hint"}>{hint}</div> : null}
    </div>
  );
});

export type MoneyInputProps = Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange" | "type" | "defaultValue" | "min" | "max"> & {
  /** Rupees as a number, or null when blank. Blank stays null: never coerce to 0. */
  value: number | null;
  onChange: (value: number | null) => void;
  /** Allow up to 2 decimals (default: whole rupees). */
  decimals?: boolean;
  allowNegative?: boolean;
  /** Largest accepted value; typing more clamps to it. */
  max?: number;
};

const MAX_DIGITS = 13;

function display(value: number | null, decimals: boolean): string {
  if (value === null || !Number.isFinite(value)) return "";
  const neg = value < 0;
  const [i, f] = Math.abs(value).toFixed(decimals ? 2 : 0).split(".");
  const frac = decimals && f && Number(f) !== 0 ? "." + f.replace(/0+$/, "") : "";
  return (neg ? "-" : "") + groupIndian(i) + frac;
}

/** ₹ prefix, live Indian grouping as you type (1,00,000), returns a number or null. */
export const MoneyInput = forwardRef<HTMLInputElement, MoneyInputProps>(function MoneyInput(
  { value, onChange, decimals = false, allowNegative = false, max, className, onBlur, ...p }, ref) {
  const ctx = useContext(Ctx);
  const inner = useRef<HTMLInputElement | null>(null);
  const [text, setText] = useState(() => display(value, decimals));
  const caret = useRef<number | null>(null);
  const last = useRef<number | null>(value);

  // Follow outside changes (a reset, a loaded profile) but not our own echo.
  useEffect(() => {
    if (value !== last.current && value !== parseINR(text)) setText(display(value, decimals));
    last.current = value;
  }, [value]); // eslint-disable-line react-hooks/exhaustive-deps

  useLayoutEffect(() => {
    if (caret.current !== null && inner.current && document.activeElement === inner.current) {
      inner.current.setSelectionRange(caret.current, caret.current);
    }
    caret.current = null;
  });

  function handle(raw: string, pos: number | null) {
    const neg = allowNegative && raw.trim().startsWith("-");
    const before = pos === null ? raw.length : pos;
    const keep = (s: string) => s.replace(decimals ? /[^\d.]/g : /\D/g, "");
    const significant = keep(raw.slice(0, before)).length;     // digits (and the dot) left of the caret
    const clean = keep(raw);
    let intPart = clean, frac: string | null = null;
    if (decimals && clean.includes(".")) {
      const at = clean.indexOf(".");
      intPart = clean.slice(0, at);
      frac = clean.slice(at + 1).replace(/\./g, "").slice(0, 2);
    }
    intPart = intPart.replace(/^0+(?=\d)/, "").slice(0, MAX_DIGITS);
    const next = (neg ? "-" : "") + groupIndian(intPart) + (frac !== null ? "." + frac : "");
    // Put the caret after the same number of digits as before.
    let seen = 0, at = next.length;
    if (significant === 0) at = neg ? 1 : 0;
    else for (let i = 0; i < next.length; i++) { if (/[\d.]/.test(next[i])) seen++; if (seen === significant) { at = i + 1; break; } }
    caret.current = at;
    setText(next);
    let n = parseINR(next);
    if (n !== null && max !== undefined && n > max) n = max;
    last.current = n;
    onChange(n);
  }

  return (
    <div className={"ui-money" + (className ? " " + className : "")} data-invalid={ctx?.invalid || p["aria-invalid"] ? "true" : undefined} data-disabled={p.disabled ? "true" : undefined}>
      <span className="ui-money-sym" aria-hidden="true">₹</span>
      <input
        ref={(el) => { inner.current = el; if (typeof ref === "function") ref(el); else if (ref) ref.current = el; }}
        type="text" inputMode={decimals ? "decimal" : "numeric"} autoComplete="off"
        required={ctx?.required || p.required}
        {...p} {...wire(ctx, p)}
        value={text}
        onChange={(e) => handle(e.target.value, e.target.selectionStart)}
        onBlur={(e) => { setText(display(parseINR(text), decimals)); onBlur?.(e); }}
      />
    </div>
  );
});

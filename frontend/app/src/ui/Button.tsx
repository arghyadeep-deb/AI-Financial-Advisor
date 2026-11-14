import { forwardRef, type AnchorHTMLAttributes, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Spinner } from "./Icons";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
type Look = { variant?: ButtonVariant; size?: "md" | "sm"; block?: boolean };

const cls = (v: ButtonVariant, size: string, block?: boolean, extra?: string) =>
  ["ui-btn", "ui-btn-" + v, size === "sm" ? "ui-btn-sm" : "", block ? "ui-btn-block" : "", extra ?? ""].filter(Boolean).join(" ");

export type ButtonProps = Look & ButtonHTMLAttributes<HTMLButtonElement> & {
  /** Disables the button, sets aria-busy and shows a spinner. */
  loading?: boolean;
  /** Text shown while loading (e.g. "Saving…"). Defaults to the normal label. */
  loadingLabel?: ReactNode;
  /** Optional leading icon element (use <Icon name="…"/>). */
  icon?: ReactNode;
};

/** One primary button per view. 44px tall, 6px radius. */
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "secondary", size = "md", block, loading, loadingLabel, icon, className, children, disabled, type = "button", ...rest }, ref) {
  return (
    <button ref={ref} type={type} className={cls(variant, size, block, className)} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? <Spinner /> : icon}
      {loading && loadingLabel !== undefined ? loadingLabel : children}
    </button>
  );
});

/** A link that looks like a button (navigation, not an action). */
export function LinkButton({ variant = "secondary", size = "md", block, className, icon, children, ...rest }:
  Look & AnchorHTMLAttributes<HTMLAnchorElement> & { icon?: ReactNode }) {
  return <a className={cls(variant, size, block, className)} {...rest}>{icon}{children}</a>;
}

/** 44px icon-only button. `label` is the accessible name (required). */
export const IconButton = forwardRef<HTMLButtonElement, ButtonHTMLAttributes<HTMLButtonElement> & { label: string; pressed?: boolean }>(
  function IconButton({ label, pressed, className, children, type = "button", ...rest }, ref) {
    return <button ref={ref} type={type} aria-label={label} aria-pressed={pressed} className={"ui-iconbtn" + (className ? " " + className : "")} {...rest}>{children}</button>;
  });

/** Icon-only link, same look as IconButton. */
export function IconLink({ label, className, children, ...rest }: AnchorHTMLAttributes<HTMLAnchorElement> & { label: string }) {
  return <a aria-label={label} className={"ui-iconbtn" + (className ? " " + className : "")} {...rest}>{children}</a>;
}

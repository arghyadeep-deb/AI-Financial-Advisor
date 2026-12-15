import type { ReactNode } from "react";

export type Column<R> = {
  key: string;
  header: ReactNode;
  /** right = money and numbers. Numbers use tabular figures. */
  align?: "left" | "right";
  /** Render the first-column cell as a row header (<th scope="row">). */
  rowHeader?: boolean;
  /** How to show the cell; default is row[key]. */
  render?: (row: R, index: number) => ReactNode;
};

export type TableProps<R> = {
  caption: ReactNode;
  /** Hide the caption visually but keep it for screen readers. */
  captionHidden?: boolean;
  columns: Column<R>[];
  rows: R[];
  getKey: (row: R, index: number) => string | number;
  /** A total row under a strong rule: cell content by column key. */
  total?: Record<string, ReactNode>;
  /** Minimum width before the table scrolls sideways inside its own box (default 560). */
  minWidth?: number;
  /** Inside a Card with flush body this removes the outer border. */
  bare?: boolean;
  /** On phones show each row as a small card (label and value pairs) instead of scrolling sideways. Use it when a money column would sit off screen. */
  stack?: boolean;
  className?: string;
};

/** Tabular numerals, right-aligned money, optional total row. Scrolls inside .table-scroll, never the page. */
export function Table<R>({ caption, captionHidden, columns, rows, getKey, total, minWidth = 560, bare, stack, className }: TableProps<R>) {
  const wide = minWidth > 560 ? " ui-table-w" + Math.min(1200, Math.ceil(minWidth / 40) * 40) : "";
  return (
    <div className={"table-scroll ui-tablebox" + (bare ? " ui-tablebox-bare" : "") + (stack ? " ui-tablebox-stack" : "") + (className ? " " + className : "")} tabIndex={0} role="region" aria-label={typeof caption === "string" ? caption : "Table"}>
      <table className={"ui-table" + wide + (stack ? " ui-table-stack" : "")} role={stack ? "table" : undefined}>
        <caption className={captionHidden ? "sr-only" : "ui-table-caption"}>{caption}</caption>
        <thead>
          <tr role={stack ? "row" : undefined}>{columns.map((c) => <th key={c.key} scope="col" role={stack ? "columnheader" : undefined} className={c.align === "right" ? "ui-right" : undefined}>{c.header}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={getKey(r, i)} role={stack ? "row" : undefined}>
              {columns.map((c) => {
                const content = c.render ? c.render(r, i) : ((r as Record<string, ReactNode>)[c.key]);
                const label = stack && typeof c.header === "string" ? c.header : undefined;
                return c.rowHeader
                  ? <th key={c.key} scope="row" role={stack ? "rowheader" : undefined} data-label={label} className={c.align === "right" ? "ui-right" : undefined}>{content}</th>
                  : <td key={c.key} role={stack ? "cell" : undefined} data-label={label} className={c.align === "right" ? "ui-right" : undefined}>{content}</td>;
              })}
            </tr>
          ))}
          {total ? (
            <tr className="ui-table-total">
              {columns.map((c, i) => i === 0
                ? <th key={c.key} scope="row">{total[c.key] ?? "Total"}</th>
                : <td key={c.key} className={c.align === "right" ? "ui-right" : undefined}>{total[c.key] ?? null}</td>)}
            </tr>
          ) : null}
        </tbody>
      </table>
    </div>
  );
}

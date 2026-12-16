// Import a bank CSV by telling us which column is which. Preview every row first; nothing is saved until you confirm.
// With the pilot preview on, a text PDF statement can be chosen too: the server reads its table and the rows get
// the very same checks and preview as a CSV.
import { useState } from "react";
import { api } from "../../lib";
import { formatDate } from "../../format";
import { Banner, Button, Checkbox, Field, Ledger, Select, Table, toast } from "../../ui";
import { exact } from "../money/common";

const PROBLEM: Record<string, string> = {
  invalid_date: "The date does not match the date format you chose.",
  future_date: "The date is in the future.",
  invalid_amount: "The amount is not a valid number with at most 2 decimals. It may be empty, zero in a single amount column, negative in a debit or credit column (use a positive number there), or both debit and credit may have an amount. A 0 or 0.00 in the unused debit or credit column is fine.",
  invalid_description: "The description is empty or too long.",
  duplicate_reference: "This reference number appears more than once.",
  missing_columns: "This row has fewer columns than the mapping needs.",
  empty_statement: "No data rows were found.",
  possible_duplicate_of_line: "Looks the same as an earlier row (same date, amount and text). Check it is a real repeat.",
  formula_like_text_neutralised: "Text starting with = + - or @ was made safe.",
};
/** Row problems that read differently for a PDF, where there is no column mapping to blame. */
const PDF_PROBLEM: Record<string, string> = {
  invalid_date: "Advisor could not read this date.",
  invalid_amount: "Advisor could not read this amount.",
  invalid_description: "This row has no description, or it is too long.",
  unknown_direction: "Advisor could not tell whether this is money in or money out. Download a CSV from your bank instead.",
  possible_duplicate_of_line: "Looks the same as an earlier row (same date, amount and text). Check it is a real repeat.",
};
/** Whole-request problems the server reports as a code (422). Row problems use PROBLEM above. */
const REQUEST_PROBLEM: Record<string, string> = {
  invalid_balance: "One of the balances is not a valid amount. Use digits with at most 2 decimals, for example 12,500.75.",
  missing_balance: "Enter both the opening and the closing balance, or leave both empty.",
};
const BALANCE_SHAPE = /^-?(\d+|\d{1,3}(,\d{2,3})+)(\.\d{1,2})?$/;
const monthLabel = (m: string) => { const [y, mo] = m.split("-").map(Number); return new Date(y, mo - 1, 1).toLocaleDateString("en-IN", { month: "long", year: "numeric" }); };
const DATE_FORMATS = [["%d/%m/%Y", "31/12/2025 (day/month/year)"], ["%d-%m-%Y", "31-12-2025"], ["%Y-%m-%d", "2025-12-31"], ["%m/%d/%Y", "12/31/2025 (month/day/year)"]];
const DELIMS = [[",", "Comma ( , )"], [";", "Semicolon ( ; )"], ["\t", "Tab"]];
const MODES = [["signed", "One amount column (negative = money out)"], ["debit_credit", "Separate debit and credit columns"]];
const opt = (l: string[][]) => l.map(([value, label]) => ({ value, label }));

// Display-only split of the header line so the user can pick columns. The server does the real, strict parsing.
function headerCells(text: string, delimiter: string): string[] {
  const line = text.replace(/^﻿/, "").split(/\r?\n/)[0] || "";
  const cells: string[] = []; let cur = "", quoted = false;
  for (const ch of line) {
    if (ch === '"') quoted = !quoted;
    else if (ch === delimiter && !quoted) { cells.push(cur); cur = ""; }
    else cur += ch;
  }
  cells.push(cur);
  return cells.slice(0, 40);
}

/** Best guess at the column layout from header names and the first date. Display-only; every choice stays editable. */
export function guessMapping(text: string, delimiter: string) {
  const head = headerCells(text, delimiter).map((c) => c.trim().toLowerCase());
  const find = (re: RegExp, skip: number[] = []) => head.findIndex((c, i) => !skip.includes(i) && re.test(c));
  const date = find(/(^|\b)(txn |transaction |value |posting )?date\b/);
  const desc = find(/desc|narration|particular|details|remark/);
  const ref = find(/ref|chq|cheque|utr/, [date, desc]);
  const debit = find(/debit|withdraw|\bdr\b|paid out|money out/);
  const credit = find(/credit|deposit|\bcr\b|paid in|money in/, [desc]);
  const amount = find(/amount|amt/, [debit, credit]);
  const second = text.replace(/^\uFEFF/, "").split(/\r?\n/)[1] || "";
  const firstDate = date >= 0 ? headerCells(second, delimiter)[date]?.trim() || "" : "";
  const fmt = /^\d{4}-\d{2}-\d{2}$/.test(firstDate) ? "%Y-%m-%d" : /^\d{2}-\d{2}-\d{4}$/.test(firstDate) ? "%d-%m-%Y"
    : /^\d{2}\/\d{2}\/\d{4}$/.test(firstDate) ? "%d/%m/%Y" : null;
  const found = [date, desc, debit, credit, amount].filter((i) => i >= 0).length;
  return {
    found: found >= 2,
    mode: debit >= 0 && credit >= 0 ? "debit_credit" : amount >= 0 ? "signed" : null,
    cols: { date, desc, ref, amount, debit, credit },
    fmt,
  };
}

type Problem = { line: number; code: string; other_line?: number; message?: string; column?: string };

function Problems({ list, kind, pdf }: { list: Problem[]; kind: "bad" | "warn"; pdf?: boolean }) {
  if (!list.length) return null;
  return (
    <div className="mn-stack-sm">
      <Banner kind={kind} lead={kind === "bad" ? "Fix these before importing." : "Please check."}>{kind === "bad" ? "The file cannot be imported as it is." : "These rows can still be imported."}</Banner>
      <Table caption="Rows to look at" captionHidden minWidth={420} columns={[
        { key: "line", header: pdf ? "Row" : "Line", rowHeader: true, render: (p: Problem) => String(p.line) },
        { key: "problem", header: "Problem", render: (p: Problem) => (p.message && !pdf ? p.message : (pdf && PDF_PROBLEM[p.code]) || PROBLEM[p.code] || p.code) + (p.other_line ? (pdf ? " (row " : " (line ") + p.other_line + ")" : "") },
      ]} rows={list.slice(0, 50)} getKey={(p, i) => p.line + ":" + p.code + ":" + i} />
    </div>
  );
}

/** Base64 of a file's bytes, in chunks so a large PDF does not overflow the call stack. */
function toBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let out = "";
  for (let i = 0; i < bytes.length; i += 0x8000) out += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(out);
}
const sizeLabel = (n: number) => (n >= 1024 * 1024 ? +(n / (1024 * 1024)).toFixed(1) + " MB" : Math.max(1, Math.floor(n / 1024)) + " KB");

/** Present only while the server says text PDFs are accepted (pilot preview). */
export type PdfLimits = { maxBytes: number; maxPages: number };

export function Mapped({ accounts, onChange, pdf }: { accounts: { id: string; label: string }[]; onChange: () => void; pdf?: PdfLimits | null }) {
  const [acct, setAcct] = useState(accounts[0]?.id ?? "");
  const [text, setText] = useState("");
  const [delim, setDelim] = useState(",");
  const [header, setHeader] = useState(true);
  const [fmt, setFmt] = useState(DATE_FORMATS[0][0]);
  const [mode, setMode] = useState("signed");
  const [cols, setCols] = useState<Record<string, string>>({ date: "0", desc: "1", ref: "", amount: "2", debit: "0", credit: "1" });
  const [msg, setMsg] = useState<string | null>(null);
  const [msgKind, setMsgKind] = useState<"bad" | "warn">("bad");
  const [result, setResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [opening, setOpening] = useState("");
  const [closing, setClosing] = useState("");
  const [orderOk, setOrderOk] = useState(false);
  const [pdfData, setPdfData] = useState<string | null>(null);

  const cells = text ? headerCells(text, delim) : [];
  const colOpts = (withNone?: boolean) => [
    ...(withNone ? [{ value: "", label: "None" }] : []),
    ...cells.map((c, i) => ({ value: String(i), label: "Column " + (i + 1) + (header && c.trim() ? ": " + c.trim().slice(0, 30) : "") })),
  ];
  const clearResult = () => { setResult(null); setMsg(null); setOrderOk(false); };

  async function pickFile(f: File | undefined) {
    clearResult(); setText(""); setPdfData(null);
    if (!f) return;
    if (pdf && (/\.pdf$/i.test(f.name) || f.type === "application/pdf")) {
      if (f.size > pdf.maxBytes) { setMsg("This PDF is larger than " + sizeLabel(pdf.maxBytes) + ". Download a shorter date range from your bank, for example one to three months at a time."); setMsgKind("bad"); return; }
      setPdfData(toBase64(await f.arrayBuffer()));
      setMsg("Advisor will read the transactions from this PDF. Press Preview to check every row before anything is saved."); setMsgKind("warn");
      return;
    }
    if (pdf && !/\.csv$/i.test(f.name) && f.type !== "text/csv") { setMsg("Scanned files and photos are not supported. Download a CSV or a text PDF statement from your bank's net banking."); setMsgKind("bad"); return; }
    if (!/\.csv$/i.test(f.name) && f.type !== "text/csv") { setMsg("Scanned files, photos and PDFs are not supported yet. Export a CSV from your bank instead."); setMsgKind("bad"); return; }
    if (f.size > 5 * 1024 * 1024) { setMsg("That file is too large."); setMsgKind("bad"); return; }
    const t = await f.text();
    const n = headerCells(t, delim).length;
    const base = { date: "0", desc: n > 1 ? "1" : "0", ref: "", amount: n > 2 ? "2" : "0", debit: "0", credit: n > 1 ? "1" : "0" };
    const g = guessMapping(t, delim);
    if (g.found) {
      const pick = (i: number, fallback: string) => (i >= 0 ? String(i) : fallback);
      setCols({ date: pick(g.cols.date, base.date), desc: pick(g.cols.desc, base.desc), ref: pick(g.cols.ref, ""),
        amount: pick(g.cols.amount, base.amount), debit: pick(g.cols.debit, base.debit), credit: pick(g.cols.credit, base.credit) });
      if (g.mode) setMode(g.mode);
      if (g.fmt) setFmt(g.fmt);
      setHeader(true);
      setMsg("Columns were matched from the file's header row. Check them, then press Preview."); setMsgKind("warn");
    } else setCols(base);
    setText(t);
  }

  const num = (k: string) => (cols[k] === "" ? null : Number(cols[k]));
  const body = () => {
    const m: Record<string, unknown> = { delimiter: delim, has_header: header, date_column: num("date"), date_format: fmt, description_column: num("desc"), reference_column: num("ref"), amount_mode: mode };
    if (mode === "signed") m.amount_column = num("amount"); else { m.debit_column = num("debit"); m.credit_column = num("credit"); }
    const out: Record<string, unknown> = { csv_text: text, mapping: m };
    if (opening.trim() !== "" && closing.trim() !== "") { out.opening_rupees = opening.trim(); out.closing_rupees = closing.trim(); }
    return out;
  };
  const url = (what: string) => `/statement-accounts/${acct}/${what}`;

  async function previewPdf() {
    clearResult();
    if (!pdfData) { setMsg("Choose a PDF file first."); setMsgKind("bad"); return; }
    setBusy(true);
    const r = await api(url("pdf-preview"), { method: "POST", body: { pdf_base64: pdfData } });
    setBusy(false);
    // The server's message says in plain words what was wrong (scanned, password-protected, no table, too long).
    if (!r.ok) { setMsg(r.data?.detail?.message ?? r.error); setMsgKind("bad"); return; }
    setResult(r.data);
  }

  async function preview() {
    clearResult();
    if (!text) { setMsg("Choose a CSV file first."); setMsgKind("bad"); return; }
    if ((opening.trim() === "") !== (closing.trim() === "")) { setMsg(REQUEST_PROBLEM.missing_balance); setMsgKind("bad"); return; }
    if ([opening, closing].some((b) => b.trim() !== "" && !BALANCE_SHAPE.test(b.trim()))) { setMsg(REQUEST_PROBLEM.invalid_balance); setMsgKind("bad"); return; }
    setBusy(true);
    const r = await api(url("mapped-preview"), { method: "POST", body: body() });
    setBusy(false);
    if (!r.ok) { setMsg(REQUEST_PROBLEM[r.data?.detail?.code] ?? r.error); setMsgKind("bad"); return; }
    setResult(r.data);
  }

  async function confirm() {
    setBusy(true);
    const u = pdfData
      ? await api(url("pdf-uploads"), { method: "POST", body: { pdf_base64: pdfData, confirm: true, expected_rows: result.row_count } })
      : await api(url("mapped-uploads"), { method: "POST", body: { ...body(), confirm: true, expected_rows: result.row_count } });
    setBusy(false);
    if (u.ok) { toast("Imported. Review the rows in the list below before anything counts."); setResult(null); if (pdfData) setMsg(null); onChange(); }
    else { setMsg(REQUEST_PROBLEM[u.data?.detail?.code] ?? u.error); setMsgKind("bad"); }
  }

  const col = (k: string, label: string, none?: boolean) => (
    <Field label={label} id={"mp_" + k}><Select options={colOpts(none)} value={cols[k]} onChange={(e) => { setCols((c) => ({ ...c, [k]: e.target.value })); clearResult(); }} /></Field>
  );

  return (
    <div className="mn-stack">
      <p className="mn-note">Tested formats: CSV with Date, Description, Debit, Credit and Balance columns, and text-based statements. PDFs from some layouts may not read; CSV is the reliable route.</p>
      <p className="mn-note-2">Tell us which column is which. You see every row checked before anything is saved, then you review it again before it counts.</p>
      {pdf ? <p className="mn-note">You can also choose the statement PDF you downloaded from your bank's net banking (up to {pdf.maxPages} pages and {sizeLabel(pdf.maxBytes)}). Advisor reads its transaction table, so there are no columns to pick. Scanned or photographed pages and password-protected PDFs cannot be read, and no password is ever asked for.</p> : null}
      <div className="mn-grid">
        <Field label="Account" id="mp_acct"><Select options={accounts.map((a) => ({ value: a.id, label: a.label }))} value={acct} onChange={(e) => { setAcct(e.target.value); clearResult(); }} /></Field>
        <Field label={pdf ? "CSV or PDF file" : "CSV file"} id="mp_file">
          <input id="mp_file" className="ui-input mn-file" type="file" accept={pdf ? ".csv,text/csv,.pdf,application/pdf" : ".csv,text/csv"} onChange={(e) => void pickFile(e.target.files?.[0])} />
        </Field>
      </div>
      {text ? (
        <div className="mn-stack">
          <div className="mn-grid">
            <Field label="Separator" id="mp_delim"><Select options={opt(DELIMS)} value={delim} onChange={(e) => { setDelim(e.target.value); clearResult(); }} /></Field>
            <div><Checkbox id="mp_header" label="First row is a header" checked={header} onChange={(e) => { setHeader(e.target.checked); clearResult(); }} /></div>
          </div>
          <div className="mn-grid">
            {col("date", "Date column")}
            <Field label="Date format" id="mp_fmt"><Select options={opt(DATE_FORMATS)} value={fmt} onChange={(e) => { setFmt(e.target.value); clearResult(); }} /></Field>
            {col("desc", "Description column")}
            {col("ref", "Reference column (optional)", true)}
          </div>
          <div className="mn-grid">
            <Field label="How amounts are shown" id="mp_mode"><Select options={opt(MODES)} value={mode} onChange={(e) => { setMode(e.target.value); clearResult(); }} /></Field>
            {mode === "signed" ? col("amount", "Amount column") : <>{col("debit", "Debit column (money out)")}{col("credit", "Credit column (money in)")}</>}
          </div>
          <div className="mn-grid">
            <Field label="Opening balance in rupees (optional)" id="mp_open" hint="Use this and the closing balance to check the rows add up.">
              <input id="mp_open" className="ui-input" type="text" inputMode="decimal" autoComplete="off" value={opening} onChange={(e) => { setOpening(e.target.value); clearResult(); }} />
            </Field>
            <Field label="Closing balance in rupees (optional)" id="mp_close" hint="Enter both balances, or leave both empty.">
              <input id="mp_close" className="ui-input" type="text" inputMode="decimal" autoComplete="off" value={closing} onChange={(e) => { setClosing(e.target.value); clearResult(); }} />
            </Field>
          </div>
          <div className="mn-actions"><Button variant="secondary" loading={busy && !result} loadingLabel="Checking…" onClick={() => void preview()}>Preview</Button></div>
        </div>
      ) : null}
      {pdfData ? (
        <div className="mn-actions"><Button variant="secondary" loading={busy && !result} loadingLabel="Reading the PDF…" onClick={() => void previewPdf()}>Preview</Button></div>
      ) : null}
      <div aria-live="polite">{msg ? <Banner kind={msgKind}>{msg}</Banner> : null}</div>
      {result ? (
        <div className="mn-stack">
          <Problems list={result.errors || []} kind="bad" pdf={result.source === "pdf"} />
          <Problems list={(result.warnings || []).filter((w: Problem) => w.code !== "balance_mismatch")} kind="warn" pdf={result.source === "pdf"} />
          {result.ok ? (
            <>
              {result.balance_check === "verified" ? <Banner kind="ok" lead="Balances check out.">{result.source === "pdf" ? "The opening balance plus every row equals the closing balance on the statement." : "The opening balance plus every row equals the closing balance you entered."}</Banner> : null}
              {result.balance_check === "mismatch" ? (
                <Banner kind="bad" lead="The balances do not match the rows.">
                  {result.source === "pdf"
                    ? <>The opening balance plus the rows comes to {exact(Math.abs(result.difference_paise))} {result.difference_paise > 0 ? "more" : "less"} than the closing balance on the statement, so a row may have been missed or misread. This PDF cannot be imported. Download a CSV from your bank instead.</>
                    : <>The opening balance plus the rows comes to {exact(Math.abs(result.difference_paise))} {result.difference_paise > 0 ? "more" : "less"} than the closing balance you entered. This file cannot be imported until that is fixed: check the balances you typed, the column choices and the date range.</>}
                </Banner>
              ) : null}
              {result.balance_check === "unverified" ? <p className="mn-note">{result.source === "pdf" ? "Advisor could not find the opening and closing balances on this statement, so the rows have not been checked against a closing balance." : "No balances were entered, so the rows have not been checked against a closing balance."}</p> : null}
              {result.date_order_ambiguous ? (
                <div className="mn-stack-sm">
                  <Banner kind="warn" lead="Check the day and month order.">Every date in this file could be read either way round. {result.source === "pdf" ? "Advisor read them as day/month/year, the usual order on Indian statements." : <>You chose {DATE_FORMATS.find(([v]) => v === fmt)?.[1] ?? fmt}.</>} The first row reads as {formatDate(result.rows?.[0]?.posting_date)}. Make sure that is right before importing.</Banner>
                  <Checkbox id="mp_order_ok" label="The day and month order is correct" checked={orderOk} onChange={(e) => setOrderOk(e.target.checked)} />
                </div>
              ) : null}
              <Ledger className="ui-ledger-wrap" caption="What the file contains" rows={[
                { label: "Rows", value: String(result.row_count) },
                { label: "From", value: formatDate(result.start_date) },
                { label: "To", value: formatDate(result.end_date) },
                { label: "Months covered", value: Array.isArray(result.months) && result.months.length ? result.months.map(monthLabel).join(", ") : "not available" },
              ]} />
              <Table stack caption="Rows as they will be imported" captionHidden minWidth={520} columns={[
                { key: "d", header: "Date", render: (x: any) => formatDate(x.posting_date) },
                { key: "t", header: "Description", render: (x: any) => x.description },
                { key: "a", header: "Amount", align: "right", render: (x: any) => exact(x.amount_paise) },
              ]} rows={result.rows} getKey={(_x, i) => i} />
              {result.row_count > result.rows.length ? <p className="mn-note">Showing the first {result.rows.length} rows. Every row was checked.</p> : null}
              <div className="mn-actions"><Button variant="primary" loading={busy} loadingLabel="Importing…" disabled={result.balance_check === "mismatch" || (result.date_order_ambiguous && !orderOk)} onClick={() => void confirm()}>{"Import " + result.row_count + " rows for review"}</Button></div>
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

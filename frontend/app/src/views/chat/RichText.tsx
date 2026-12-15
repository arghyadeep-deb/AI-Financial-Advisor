import type { ReactNode } from "react";
import { indianizeText } from "../../format";

/**
 * Light Markdown for AI replies: **bold**, "- " / "1. " lists and "#" headings.
 * Builds React elements only (no HTML injection), so stored or streamed text stays safe.
 * Anything else shows as plain text, with single line breaks kept.
 */

type Block =
  | { kind: "p"; lines: string[] }
  | { kind: "ul"; items: string[] }
  | { kind: "ol"; items: string[]; start: number }
  | { kind: "h"; text: string };

const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBER = /^\s*(\d{1,2})[.)]\s+(.*)$/;
const HEADING = /^\s*#{1,6}\s+(.*)$/;

/** "Do this: 1. Build the fund 2. Then prepay" on one line -> one line per item. Needs both a 1. and a 2. */
function splitInlineList(line: string): string[] {
  if (!/(^|\s)1[.)]\s/.test(line) || !/\s2[.)]\s/.test(line)) return [line];
  return line.split(/\s+(?=\d{1,2}[.)]\s)/).filter((part) => part.trim());
}

export function parseBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  const last = () => blocks[blocks.length - 1];
  for (const raw of text.replace(/\r\n?/g, "\n").split("\n").flatMap(splitInlineList)) {
    const line = raw.trimEnd();
    if (!line.trim()) { blocks.push({ kind: "p", lines: [] }); continue; }
    const h = HEADING.exec(line);
    const b = BULLET.exec(line);
    const n = NUMBER.exec(line);
    const prev = last();
    if (h) blocks.push({ kind: "h", text: h[1] });
    else if (b) { if (prev?.kind === "ul") prev.items.push(b[1]); else blocks.push({ kind: "ul", items: [b[1]] }); }
    else if (n) { if (prev?.kind === "ol") prev.items.push(n[2]); else blocks.push({ kind: "ol", items: [n[2]], start: Number(n[1]) || 1 }); }
    else if (prev?.kind === "p") prev.lines.push(line);
    else if ((prev?.kind === "ul" || prev?.kind === "ol") && /^\s{2,}\S/.test(raw)) prev.items[prev.items.length - 1] += " " + line.trim();
    else blocks.push({ kind: "p", lines: [line] });
  }
  return blocks.filter((blk) => blk.kind !== "p" || blk.lines.length);
}

/** **bold** and __bold__ become <strong>; stray single * around a word are dropped. */
export function inline(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  const parts = indianizeText(text).split(/(\*\*[^*\n]+?\*\*|__[^_\n]+?__)/g);
  parts.forEach((part, i) => {
    if (!part) return;
    const bold = /^\*\*(.+)\*\*$/.exec(part) || /^__(.+)__$/.exec(part);
    if (bold) out.push(<strong key={i}>{bold[1]}</strong>);
    else out.push(part.replace(/(^|[\s(])\*(\S[^*\n]*?\S|\S)\*(?=[\s).,;:!?]|$)/g, "$1$2").replace(/`([^`\n]+)`/g, "$1"));
  });
  return out;
}

export function RichText({ text }: { text: string }) {
  return (
    <>
      {parseBlocks(text).map((blk, i) => {
        if (blk.kind === "h") return <p key={i} className="msg-head"><strong>{inline(blk.text)}</strong></p>;
        if (blk.kind === "ul") return <ul key={i}>{blk.items.map((it, j) => <li key={j}>{inline(it)}</li>)}</ul>;
        if (blk.kind === "ol") return <ol key={i} start={blk.start}>{blk.items.map((it, j) => <li key={j}>{inline(it)}</li>)}</ol>;
        return <p key={i}>{blk.lines.map((l, j) => <span key={j}>{j ? <br /> : null}{inline(l)}</span>)}</p>;
      })}
    </>
  );
}

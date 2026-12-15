import type { ReactNode } from "react";
import { formatINR, indianizeText } from "../../format";
import "./cards.css";

/** One verified catalogue record, as the backend returns it. Nothing here is computed in the browser. */
export type CardRecord = {
  card_name?: string; bank?: string; annual_fee?: number | null;
  why_recommended?: string; key_benefits?: unknown; estimated_annual_savings?: number | null;
  watch_out?: string; eligibility?: string;
  /** Issuer-permitted or licensed artwork matched to this record. Absent when none is on file. */
  art?: { src: string; alt: string };
};

const plain = (t: unknown) => indianizeText(String(t).replace(/\[([^\[\]]*)\]/g, (_m, inner: string) => inner.replace(/['"]/g, "").replace(/\s*,\s*/g, ", ")));
const list = (v: unknown): string[] => (Array.isArray(v) ? v.map(String) : []);

/** Product visual. With matched artwork it shows the image; otherwise a text-led face carrying only the real bank and product name.
 *  It draws no logo, chip, network mark or card number, because none of those are on file. */
export function CardArt({ card }: { card: CardRecord }) {
  const name = card.card_name || "Card";
  if (card.art) return <img className="cp-art" src={card.art.src} alt={card.art.alt} loading="lazy" />;
  return (
    <div className="cp-art cp-art-text" role="img" aria-label={(card.bank ? card.bank + " " : "") + name}>
      <span className="cp-art-bank">{card.bank || "Issuer"}</span>
      <span className="cp-art-name">{name}</span>
    </div>
  );
}

function Facts({ card }: { card: CardRecord }) {
  const fee = card.annual_fee !== undefined && card.annual_fee !== null ? formatINR(card.annual_fee) : "Not stated";
  const benefit = card.estimated_annual_savings ? formatINR(card.estimated_annual_savings) : null;
  return (
    <dl className="cp-facts">
      <div><dt>Annual fee</dt><dd>{fee}</dd></div>
      {benefit ? <div><dt>Estimated yearly benefit</dt><dd>{benefit}</dd></div> : null}
    </dl>
  );
}

export function CardProduct({ card }: { card: CardRecord }) {
  const benefits = list(card.key_benefits);
  return (
    <li className="cp-card">
      <CardArt card={card} />
      <div className="cp-body">
        <h3 className="cp-name">{card.card_name || "Card"}</h3>
        {card.bank ? <p className="cp-bank">{card.bank}</p> : null}
        <Facts card={card} />
        {card.why_recommended ? <p className="cp-why">{plain(card.why_recommended)}</p> : null}
        {benefits.length ? <ul className="cp-benefits">{benefits.map((b, i) => <li key={i}>{plain(b)}</li>)}</ul> : null}
        <div className="cp-watch">
          <h4>Watch out</h4>
          <p>{card.watch_out ? plain(card.watch_out) : "Nothing specific was flagged. Read the issuer's fee table before you apply."}</p>
          {card.eligibility ? <p className="cp-elig">Eligibility: {plain(card.eligibility)}</p> : null}
        </div>
      </div>
    </li>
  );
}

/** Side-by-side figures for two or more cards. Only values the backend supplied are shown; a missing value reads "Not stated". */
export function CardCompareTable({ cards }: { cards: CardRecord[] }) {
  if (cards.length < 2) return null;
  const fee = (c: CardRecord) => (c.annual_fee !== undefined && c.annual_fee !== null ? formatINR(c.annual_fee) : "Not stated");
  const rows: [string, (c: CardRecord) => ReactNode][] = [
    ["Annual fee", fee],
    ["Estimated yearly benefit", (c) => (c.estimated_annual_savings ? formatINR(c.estimated_annual_savings) : "Not stated")],
    ["Eligibility", (c) => (c.eligibility ? plain(c.eligibility) : "Not stated")],
  ];
  return (
    <div className="cp-compare" tabIndex={0} role="region" aria-label="Card comparison table">
      <table>
        <caption className="sr-only">Cards compared side by side</caption>
        <thead><tr><td />{cards.map((c, i) => <th key={i} scope="col">{c.card_name || "Card"}</th>)}</tr></thead>
        <tbody>{rows.map(([label, get]) => <tr key={label}><th scope="row">{label}</th>{cards.map((c, i) => <td key={i}>{get(c)}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

export function CardResults({ cards }: { cards: CardRecord[] }) {
  return (
    <div className="cp-results">
      <ul className="cp-grid">{cards.map((c, i) => <CardProduct key={i} card={c} />)}</ul>
      <CardCompareTable cards={cards} />
    </div>
  );
}

/** Fictional records for design review only. Names are invented on purpose so no real issuer or product is implied. */
export const CARD_FIXTURE: CardRecord[] = [
  { card_name: "Everyday Sample Card", bank: "Example Bank A", annual_fee: 500, why_recommended: "Fictional record. Shows how a card with a modest fee and everyday benefits is laid out.", key_benefits: ["Sample benefit one", "Sample benefit two"], estimated_annual_savings: 4200, watch_out: "Fictional record. Fees and limits are placeholders.", eligibility: "Placeholder eligibility text" },
  { card_name: "Travel Sample Card With A Deliberately Long Product Name", bank: "Example Bank B", annual_fee: 2999, why_recommended: "Fictional record. Shows a long product name wrapping inside the card.", key_benefits: ["Sample benefit one"], estimated_annual_savings: 12850, watch_out: "Fictional record.", eligibility: "Placeholder eligibility text" },
  { card_name: "No-Fee Sample Card", bank: "Example Bank C", annual_fee: 0, why_recommended: "Fictional record. Shows a zero fee and no estimated benefit.", key_benefits: [], watch_out: undefined, eligibility: undefined },
];

/** The preview is for design review on a local machine only. It never appears on a deployed host. */
export function fixtureEnabled(): boolean {
  if (typeof location === "undefined") return false;
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  return local && /[?&#].*cardFixture=1/.test(location.href);
}

import { useEffect, useState } from "react";
import { contributionReason, contributionState, loadLast, loadProfile, section } from "../lib";
import { formatINR, indianizeText } from "../format";
import { Banner, Card, EmptyState, Icon, LinkButton, PageHeader, SkeletonRows, Table } from "../ui";
import "./stocks/stocks.css";

type Load = { profile: any; last: any } | null;
type Pick = { name?: string; company?: string; symbol?: string; sector?: string; rationale?: string; reason?: string; why_now?: string;
  amount?: number | null; allocation_percent?: number | null };

const HEAD = <PageHeader title="Stock ideas" subtitle="General education, not recommendations to buy a named security." />;
const DISCLAIMER = <p className="stk-disclaimer">Educational estimates from the information you entered. Not licensed investment, tax or credit advice.</p>;

function Arrow() { return <Icon name="arrow" size={16} />; }

/** Named stocks are switched off in the pilot: say so, say why, and give the useful things to do meanwhile. */
export function Stocks() {
  const [data, setData] = useState<Load>(null);
  useEffect(() => {
    let alive = true;
    (async () => {
      const [profile, last] = await Promise.all([loadProfile(true), loadLast(true)]);
      if (alive) setData({ profile, last });
    })();
    return () => { alive = false; };
  }, []);

  if (!data) return <>{HEAD}<div aria-busy="true"><SkeletonRows rows={3} /></div></>;
  const { profile, last } = data;

  if (!profile) {
    return <>{HEAD}<EmptyState illustration="ledger" title="Complete your profile first" actions={<LinkButton variant="primary" href="#/profile">Go to profile</LinkButton>}>
      <p>Ideas come from your own numbers, so we need your profile before we can show anything.</p></EmptyState></>;
  }
  const inv = section("investment");
  if (!inv) {
    return <>{HEAD}<EmptyState illustration="ledger" title="Run an analysis first" actions={<LinkButton variant="primary" href="#/portfolio">Open the portfolio planner</LinkButton>}>
      <p>Ideas follow your suggested split, so the analysis has to run first.</p></EmptyState></>;
  }
  const capacity = contributionState(last?.snapshot);
  const gate = inv.named_products || {};
  if (capacity === "unknown") {
    return <>{HEAD}
      <Banner kind="info" lead="Your investment capacity is unknown." action={<a href="#/profile">Open profile</a>}>
        {contributionReason(last?.snapshot)} Stock ideas are withheld until capacity is known.
      </Banner>
      <div className="stk-empty"><EmptyState illustration="ledger" framed={false} title="Named stocks and funds are switched off in the pilot">
        <p>{gate.reason ? indianizeText(String(gate.reason)) : "They stay off until suitability checks and product data are approved."}</p>
      </EmptyState></div>
      {DISCLAIMER}
    </>;
  }
  if (capacity === "none") {
    return <>{HEAD}<Banner kind="info" lead="Nothing to invest each month right now.">Your current numbers leave no money to invest, so no allocation, projection or card recommendation is shown. Close the gap first, then re-run the analysis.</Banner></>;
  }

  const picks: Pick[] = inv.stock_recommendations || [];
  const split = inv.allocation_status || {};
  if (gate.status !== "gated" && !picks.length) {
    // Ideas are on, but this plan has none. Say why, instead of calling the feature switched off.
    const moderate = split.status === "gated" && /moderate/i.test(String(split.reason || ""));
    return (
      <>
        {HEAD}
        <div className="stk-empty">
          <EmptyState illustration="ledger" framed={false} title={moderate ? "No stock ideas at the Moderate risk level" : "No stock ideas for your plan right now"}>
            <p>{moderate
              ? "In this pilot, ideas are shown only for Low or High risk comfort. You can try another level in the portfolio planner; it does not change your saved profile."
              : split.reason ? indianizeText(String(split.reason)) : "Your latest analysis did not suggest any stock ideas. Run it again after you update your profile."}</p>
            <p className="stk-next">Meanwhile you can:</p>
            <ul className="stk-links">
              <li><a href="#/portfolio">{moderate ? "Try Low or High risk in the planner" : "See your rules-based split"} <Arrow /></a></li>
              <li><a href="#/chat">Ask why we suggest index funds <Arrow /></a></li>
            </ul>
          </EmptyState>
        </div>
        {DISCLAIMER}
      </>
    );
  }
  if (gate.status === "gated" || !picks.length) {
    return (
      <>
        {HEAD}
        <div className="stk-empty">
          <EmptyState illustration="ledger" framed={false} title="Named stocks and funds are switched off in the pilot"
            actions={undefined}>
            <p>{gate.reason ? indianizeText(String(gate.reason)) : "They stay off until suitability checks and product data are approved."}</p>
            <p className="stk-next">Meanwhile you can:</p>
            <ul className="stk-links">
              <li><a href="#/portfolio">See your rules-based split <Arrow /></a></li>
              <li><a href="#/chat">Ask why we suggest index funds <Arrow /></a></li>
            </ul>
          </EmptyState>
        </div>
        {inv.stock_strategy_note ? <div className="stk-note"><Card title="General approach"><p>{indianizeText(String(inv.stock_strategy_note))}</p></Card></div> : null}
        {DISCLAIMER}
      </>
    );
  }

  return (
    <>
      {HEAD}
      <Card title="Ideas to research" flush>
        <Table bare caption="Ideas to research" captionHidden getKey={(_, i) => i} rows={picks} minWidth={560}
          columns={[
            { key: "name", header: "Name", rowHeader: true, render: (s) => s.name || s.company || s.symbol || "" },
            { key: "why", header: "Why", render: (s) => <span className="stk-why">{indianizeText(s.rationale || s.reason || s.why_now || "")}</span> },
            { key: "amount", header: "Suggested amount", align: "right",
              render: (s) => (s.amount ? formatINR(s.amount) : s.allocation_percent ? `${s.allocation_percent}% of the stock part` : "—") },
          ]} />
      </Card>
      {DISCLAIMER}
    </>
  );
}

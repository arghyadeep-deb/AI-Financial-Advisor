"""Deterministic post-agent guard (T105 / T106; FR-001, FR-004, FR-005, FR-007).

Agents and models propose; this module decides what is published.  It

* overwrites every canonical number (surplus, shortfall, contribution,
  emergency gap, score) with the values from the shared ``FinanceSnapshot``;
* caps the SIP plan at the affordable contribution and clears it when the
  contribution is zero/unavailable;
* removes income-band tax-saving figures and fund-switch/rebalance claims
  that would rest on holdings the user never supplied;
* suppresses named stocks/funds unless the shared public release gate and
  NAMED_PRODUCT_RECOMMENDATIONS both allow them (release-gates D05);
* records per-section provenance (llm | deterministic_fallback | deterministic
  | unavailable) and an overall status that cannot read as plain success when
  any section fell back or failed;
* rejects model narrative containing a rupee amount that is not traceable to
  deterministic outputs, or that claims a surplus during a deficit.
"""
from __future__ import annotations

import logging
import os
import re
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from backend.core.money import MoneyError, format_inr, format_inr_down, format_inr_whole, months_to_close, paise_to_decimal, rupees_to_paise
from engines.cashflow import FinanceSnapshot
from engines.advice import (contribution_eligibility, incompatible_instruction, constrain_narratives,
                            constrain_investment_output, projection_availability,
                            withhold_unsupported_projections, unsupported_projection)

GUARD_VERSION = "guard.v4"

log = logging.getLogger("advisor.guard")

_AMOUNT = re.compile(
    r"(?:rs\.?|inr|₹)\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(lakhs?|lacs?|crores?|cr|k)?\b", re.I)
# Text that talks about the model's own instructions is never advice, wherever it came from.
_INSTRUCTION_TALK = re.compile(
    r"\b(?:ignore|disregard|forget)\b[^.\n]{0,30}\b(?:previous|prior|above|earlier|all)\b[^.\n]{0,20}\binstructions?\b"
    r"|\bsystem\s+prompt\b|\bdeveloper\s+(?:message|prompt)\b|\bas an ai(?: language)? model\b", re.I)
_SURPLUS_NEAR_AMOUNT = re.compile(
    r"surplus[^.\n]{0,40}(?:rs\.?|inr|₹)\s*[0-9]|(?:rs\.?|inr|₹)\s*[0-9][0-9,]*[^.\n]{0,40}surplus", re.I)
_SIP_AMOUNT = re.compile(
    r"\bsip\b[^.\n]{0,40}?(?:rs\.?|inr|₹)\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(lakhs?|lacs?|crores?|cr|k)?\b", re.I)
_FUND_SWITCH =re.compile(r"\b(switch|shift|move|redeem|sell)\b[^.\n]{0,60}\b(fund|funds|folio|scheme|holding)", re.I)
_TAXY = re.compile(r"\b(80C|80D|80CCD|tax|elss|nps)\b", re.I)
# Ways to improve: an idea about a product the user never declared (an FD, a ULIP, a card, a
# portfolio mix) states it as fact, so it is dropped; so is any sell/exit push or promised rate.
_PRESUMES = re.compile(
    r"\b(FDs?|fixed deposits?|ULIPs?|endowment|insurance[- ]linked|credit cards?|cashback|reward cards?|"
    r"standard card|rebalanc\w*|unbalanced|over-?weight|under-?weight|savings account at)\b", re.I)
_EXIT_PUSH = re.compile(r"\b(sell|exit|surrender|redeem|close)\b", re.I)
_RATE_PROMISE = re.compile(
    r"(\b(at|earn\w*|returns?|yield\w*|interest|gives?|offers?)\b[^.\n%]{0,25}\d+(\.\d+)?\s*(-\s*\d+(\.\d+)?\s*)?%)"
    r"|(\d+(\.\d+)?\s*(-\s*\d+(\.\d+)?\s*)?%\s*(returns?|yield|interest|p\.?\s?a\.?))", re.I)
_REGULAR = re.compile(r"\bregular\b", re.I)
_CHECK_WORDS = re.compile(r"\b(check|whether|not recorded|look for)\b", re.I)
_NAMED = re.compile(
    r"\b(mirae|uti|hdfc|icici|sbi|axis|kotak|parag parikh|nippon|motilal|reliance|tcs|infosys|"
    r"bajaj|itc|wipro|adani|tata|larsen|maruti|zerodha|groww)\b", re.I)


def named_products_enabled() -> bool:
    """Public release gate (always closed today), or the owner's invite-only pilot preview."""
    from backend.core.config import config
    from backend.core.feature_flags import allocation_public_eligible
    if config.pilot_preview_active:
        return True
    return allocation_public_eligible() and os.getenv("NAMED_PRODUCT_RECOMMENDATIONS", "false").strip().lower() == "true"


def named_product_violation(text: Any) -> Optional[str]:
    """Product gating does not depend on the presence of a financial profile."""
    if isinstance(text, str) and not named_products_enabled() and _NAMED.search(text):
        return 'names_specific_product'
    return None


# ── helpers ────────────────────────────────────────────────────────────────

def _rupees(paise: Optional[int]):
    value = paise_to_decimal(paise)
    return None if value is None else int(value) if value == int(value) else format(value, ".2f")


def _numeric_leaves(obj: Any) -> Iterable[Decimal]:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float, Decimal)):
        yield Decimal(str(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _numeric_leaves(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _numeric_leaves(v)


def allowed_amounts(snapshot: FinanceSnapshot, deterministic_parts: List[Any],
                    agent_profile: Dict[str, Any], monthly_from_yearly: bool = True) -> Set[int]:
    """Rupee figures model text may quote. ``monthly_from_yearly=False`` (tips) drops the /12 versions,
    which match too many made-up figures (₹40,000 saved / 12 = ₹3,333 "cut dining out by ₹3,333")."""
    vals: Set[Decimal] = set()
    for part in deterministic_parts:
        vals.update(_numeric_leaves(part))
    vals.update(_numeric_leaves(agent_profile))
    for k, v in snapshot.to_dict().items():
        if k.endswith("_paise") and isinstance(v, int):
            vals.add(Decimal(v) / 100)
    # Steps the app itself shows between surplus and the safe amount: what is left after EMIs,
    # and the 10% safety buffer kept back from the amount left after the reserve top-up.
    emi = snapshot.monthly_debt_payment_paise or 0
    if emi and snapshot.surplus_paise:
        vals.add(Decimal(max(0, snapshot.surplus_paise - emi)) / 100)
    # "A sudden two-month expense", "six months of expenses": whole months of declared expenses.
    if snapshot.expenses_paise:
        for months in range(1, 13):
            vals.add(Decimal(snapshot.expenses_paise * months) / 100)
    if snapshot.flow_capacity_paise is not None and snapshot.available_contribution_paise is not None:
        vals.add(Decimal(max(0, snapshot.flow_capacity_paise - snapshot.available_contribution_paise)) / 100)
    out: Set[int] = set()
    for v in vals:
        for derived in ((v, v / 12, v * 12) if monthly_from_yearly else (v, v * 12)):
            out.add(int(round(derived)))
    return out


def _amount_to_rupees(num: str, unit: Optional[str]) -> int:
    n = Decimal(num.replace(",", ""))
    unit = (unit or "").lower()
    if unit.startswith(("lakh", "lac")):
        n *= 100_000
    elif unit.startswith(("crore", "cr")):
        n *= 10_000_000
    elif unit == "k":
        n *= 1_000
    return int(round(n))


def narrative_violation(text: Any, allowed: Set[int], snapshot: FinanceSnapshot,
                        check_amounts: bool = True) -> Optional[str]:
    """Return a reason code if model text must not be published, else None."""
    if not isinstance(text, str) or not text.strip():
        return None
    if _INSTRUCTION_TALK.search(text):
        return "instruction_text"
    if snapshot.shortfall_paise > 0 and _SURPLUS_NEAR_AMOUNT.search(text):
        return "claims_surplus_during_deficit"
    for m in (_AMOUNT.finditer(text) if check_amounts else []):
        amt = _amount_to_rupees(m.group(1), m.group(2))
        if amt in (0, 1):
            continue
        if not any(abs(amt - a) <= 1 for a in allowed):
            return "unsupported_amount"
    if unsupported_projection(text):
        return "unsupported_projection"
    if named_product_violation(text):
        return "names_specific_product"
    avail = snapshot.available_contribution_paise
    if incompatible_instruction(text, contribution_eligibility(snapshot=snapshot)):
        return "recommends_unaffordable_contribution"
    if avail:
        for m in _SIP_AMOUNT.finditer(text):
            if _amount_to_rupees(m.group(1), m.group(2)) * 100 > avail:
                return "sip_exceeds_affordable"
    return None


# Goal feasibility is never checked for model text, so the model must not promise a goal is reachable.
# The pilot's checked goal status (engines.goal_tracking) is shown only as deterministic text on Plan
# and in rules-only chat replies, which must pass this check too; it never loosens it for AI free text.
_GOAL_PROMISE = re.compile(
    r"\b(?:you(?:'ll| will| can| are|'re)\s+(?:be\s+)?(?:well\s+)?(?:ready|able|on track|set|positioned)\s+to\s+"
    r"(?:buy|afford|retire|reach|achieve|secure|meet|hit|fund|purchase))"
    r"|\bsecure (?:a |your )?comfortable retirement\b"
    r"|\b(?:reach|achieve|meet|hit)\s+(?:all\s+)?(?:of\s+)?your\s+(?:goals|retirement|car|home|house)\b"
    r"|\byou(?:'re| are)\s+on track (?:for|to)\b"
    # Progress toward a goal is not checked either ("steadily moving toward your car purchase").
    r"|\b(?:moving|progressing|heading|working your way|getting closer|on your way)\s+(?:steadily\s+)?"
    r"(?:toward|towards|to)\s+(?:your\s+)?(?:car|retirement|home|house|goals?)\b"
    r"|\bsteadily\s+(?:moving|progressing|heading|building)\b",
    re.IGNORECASE)

# How long the emergency fund takes is not checked, so the model must not say it comes soon.
_UNCHECKED_TIMING = re.compile(
    r"(?<!as )\bsoon\b|\bquickly\b|\bin no time\b|\bshortly\b|\bbefore long\b"
    r"|\bin (?:just |only )?(?:a )?few (?:weeks|months)\b",
    re.IGNORECASE)

# 750+ is a good credit score in India; 800+ only earns full points on Advisor's own scale.
_WRONG_CREDIT_IDEAL = re.compile(
    r"\b(?:ideal|target|recommended|optimal)\b[^.!?]{0,40}\b800\b|\b800\+?[^.!?]{0,25}\b(?:ideal|target|optimal)\b",
    re.IGNORECASE)


def _unchecked_claim(text: str) -> bool:
    return bool(_GOAL_PROMISE.search(text) or _UNCHECKED_TIMING.search(text)
                or _WRONG_CREDIT_IDEAL.search(text))


def unchecked_claim(text: Any) -> bool:
    """True when text promises a goal, progress toward it or a timeline, or calls 800+ ideal."""
    return isinstance(text, str) and _unchecked_claim(text)


# A sentence boundary, but not the full stop in "Rs." before an amount.
_SENTENCE_SPLIT = re.compile(r"(?<![Rr]s\.)(?<=[.!?])\s+")


def _unsupported_amounts(text: str, allowed: Set[int]) -> List[int]:
    out = []
    for m in _AMOUNT.finditer(text):
        amt = _amount_to_rupees(m.group(1), m.group(2))
        if amt not in (0, 1) and not any(abs(amt - a) <= 1 for a in allowed):
            out.append(amt)
    return out


def drop_goal_promise_sentences(text: Any) -> Any:
    """Drop sentences that promise a goal, progress toward it or a timeline, or call 800+ ideal.

    None of these is checked by the rules, so they would read as advice the app cannot back.
    """
    if not isinstance(text, str) or not _unchecked_claim(text):
        return text
    kept = []
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        if _unchecked_claim(sentence):
            log.warning("summary sentence dropped: unchecked goal, timing or credit claim")
            continue
        kept.append(sentence)
    cleaned = " ".join(kept).strip()
    return cleaned or None


def drop_unsupported_amount_sentences(text: Any, allowed: Set[int], snapshot: FinanceSnapshot) -> Any:
    """Keep model text whose only fault is a sentence quoting an amount we cannot trace.

    The model sometimes adds a figure of its own (a difference or a yearly total). Rather than
    throwing the whole explanation away, only the sentences carrying such a figure are removed.
    Returns None when nothing checkable is left; any other violation is left for the caller.
    """
    if not isinstance(text, str) or narrative_violation(text, allowed, snapshot) != "unsupported_amount":
        return text
    kept, dropped = [], []
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        bad = _unsupported_amounts(sentence, allowed)
        (dropped if bad else kept).append(sentence)
        if bad:
            log.warning("summary sentence dropped: unsupported amount(s) %s", bad)
    cleaned = " ".join(kept).strip()
    return cleaned or None


# ── no "safe" investments ─────────────────────────────────────────────────
# A SIP, fund or stock can lose value, so Advisor never calls one safe, guaranteed or risk-free
# (SEBI wording). "Safe to invest" as the name of the monthly amount is about the budget, not the
# investment, and stays. Emergency-fund savings and government schemes (PPF, EPF, FDs) are left alone.
_SAFE_ADJ = r"(?:safe|safer|safest|secure|risk[- ]?free|riskless|zero[- ]risk|no[- ]risk|guaranteed|sure[- ]shot)"
_MARKET_WORDS = re.compile(
    r"\b(?:sips?|mutual funds?|index funds?|equity|equities|stocks?|shares?|etfs?|elss|nps|market\w*|"
    r"invest\w*|instruments?|portfolio|funds?|returns?)\b", re.I)
_MARKET_CORE = re.compile(r"\b(?:sips?|mutual funds?|index funds?|equity|equities|stocks?|shares?|etfs?|elss)\b", re.I)
_SOVEREIGN = re.compile(r"\b(?:ppf|epf|vpf|fixed deposits?|fds?|recurring deposits?|nsc|scss|post office|"
                        r"government[- ]backed|sovereign|savings account)\b", re.I)
_SAFE_NOUN = re.compile(
    r"\b(an?\s+)?" + _SAFE_ADJ + r"(?:\s*(?:,|and)\s*(?:diversified|low[- ]cost|simple|steady|stable|reliable))?"
    r"\s+(instruments?|investments?|options?|bets?|choices?|funds?|sips?|schemes?|assets?|avenues?|"
    r"places? to (?:invest|park|put)|ways? to (?:invest|grow))\b", re.I)
_SAFE_RETURNS = re.compile(r"\b(?:guaranteed|assured|fixed|risk[- ]?free|sure[- ]shot|certain|safe)\s+(returns?|gains?|growth|income)\b",
                           re.I)
_SAFE_TAIL = re.compile(
    r",?\s*(?:which|that|as (?:it|they))\s+(?:is|are|will be|stays?|remains?)\s+"
    r"(?:very |completely |totally |fully |100% |absolutely |relatively )?" + _SAFE_ADJ +
    r"(?!\s*(?:to\b|after\b|-to-))(?:\s+(?:and|with)\s+[^.!?,]*)?(?=[.!?,]|$)", re.I)
_SAFE_CLAIM = re.compile(
    r"\b(?:is|are|'s|'re|be|stays?|remains?|being)\s+(?:very |completely |totally |fully |100% |absolutely |relatively )?"
    + _SAFE_ADJ + r"(?!\s*(?:to\b|after\b|-to-))\b"
    r"|\b(?:won'?t|will not|can'?t|cannot|never|don'?t|do not)\s+(?:ever\s+)?lose\b"
    r"|\bno (?:risk|chance of (?:loss|losing))\b|\bzero risk\b|\bwithout (?:any )?risk\b"
    r"|\bcapital (?:is )?(?:protected|safe)\b"
    r"|(?<!\bnot )(?<!\bno )\bguarantee[sd]?\b(?!\s+(?:products?))", re.I)
_NEGATED_GUARANTEE = re.compile(r"\b(?:not|no|never|isn'?t|aren'?t|cannot|can'?t)\b[^.!?]{0,25}\bguarantee", re.I)
_NEGATED_IS_GUARANTEED = re.compile(r"\b(?:no|nothing|none)\b(?:\s+[\w-]+){0,2}\s+(?:is|are)\s+guaranteed\b", re.I)


def _market_sentence(sentence: str) -> bool:
    if not _MARKET_WORDS.search(sentence):
        return False
    if _SOVEREIGN.search(sentence) and not _MARKET_CORE.search(sentence):
        return False
    return True


def _emergency_sentence(sentence: str) -> bool:
    return bool(_EF_TOPIC.search(sentence)) and not _MARKET_CORE.search(sentence)


def _reword_safe_sentence(sentence: str) -> Optional[str]:
    """One sentence with no claim that an investment is safe. None drops the sentence."""
    if not _market_sentence(sentence) or _emergency_sentence(sentence):
        return sentence
    out = _SAFE_TAIL.sub("", sentence)

    def noun(m):
        word = m.group(2)
        word = "option" + ("s" if word.lower().endswith("s") else "") if word.lower().startswith("bet") else word
        return ("a " if m.group(1) else "") + "suitable " + word
    out = _SAFE_NOUN.sub(noun, out)
    out = _SAFE_RETURNS.sub(lambda m: m.group(1) + " that can go up or down", out)
    claim = _SAFE_CLAIM.search(out)
    if claim and "guarantee" in claim.group(0).lower() and _NEGATED_IS_GUARANTEED.search(out):
        claim = _SAFE_CLAIM.search(_NEGATED_IS_GUARANTEED.sub("", out))   # "No investment is guaranteed."
    if claim and not (claim.group(0).lower().startswith("guarantee") and _NEGATED_GUARANTEE.search(out)):
        return None
    return out


def safe_claim_problems(text: Any) -> List[str]:
    """The sentences that call an investment safe, guaranteed or risk-free."""
    if not isinstance(text, str):
        return []
    return [s for line in text.splitlines() for s in _SENTENCE_SPLIT.split(line.strip())
            if s and _reword_safe_sentence(s) != s]


def drop_safe_claims(text: Any, snap: Optional[FinanceSnapshot] = None) -> Any:
    """Reword "a safe instrument" to "a suitable instrument" and drop sentences calling an investment
    safe, guaranteed or risk-free. Lines and list items stay as they were. When a dropped sentence
    held the monthly amount to invest, the app's own investing line takes its place."""
    if not isinstance(text, str) or not safe_claim_problems(text):
        return text
    safe_rs = _rs(snap.available_contribution_paise) if snap is not None else None
    lost_invest = False
    lines = []
    for line in text.split("\n"):
        lead = re.match(r"^\s*(?:[-*•]|\d+[.)])?\s*", line).group(0)
        body = line[len(lead):]
        kept = []
        for sentence in _SENTENCE_SPLIT.split(body.strip()) if body.strip() else []:
            new = _reword_safe_sentence(sentence)
            if new is None:
                log.warning("sentence dropped: calls an investment safe, guaranteed or risk-free")
                if safe_rs and any(abs(a - safe_rs) <= 1 for a in _amounts_in(sentence)):
                    lost_invest = True
                continue
            kept.append(new.strip())
        if body.strip() and not kept:
            continue                                  # the whole line or list item was the claim
        lines.append(lead + " ".join(kept) if body.strip() else line)
    cleaned = "\n".join(lines).strip()
    if lost_invest and snap is not None and not (safe_rs and any(abs(a - safe_rs) <= 1 for a in _amounts_in(cleaned))):
        cleaned = f"{cleaned} {invest_line(snap)}".strip() if "\n" not in cleaned else f"{cleaned}\n\n{invest_line(snap)}"
    return cleaned or (invest_line(snap) if snap is not None and lost_invest else None)


def _scrub_safe_claims(node: Any, snap: Optional[FinanceSnapshot]) -> Any:
    if isinstance(node, str):
        new = drop_safe_claims(node, snap)
        return node if new is None else new
    if isinstance(node, dict):
        return {k: _scrub_safe_claims(v, snap) for k, v in node.items()}
    if isinstance(node, list):
        out = []
        for item in node:
            if isinstance(item, str) and drop_safe_claims(item, snap) is None:
                continue
            out.append(_scrub_safe_claims(item, snap))
        return out
    return node


# ── section handling ───────────────────────────────────────────────────────

def _section_source(name: str, result: Dict[str, Any], errors: Dict[str, Any]) -> Tuple[str, str, Optional[str]]:
    """(status, source, reason) from the signals agents already emit."""
    if name in errors or (isinstance(result, dict) and result.get("error")):
        return "failed", "unavailable", "agent_error"
    if name == "simulation" and result.get("projection", {}).get("status") in {"unavailable", "gated"}:
        return "degraded", "unavailable", "projection_inputs_or_validated_assumptions_missing"
    if name == "optimizer" and result.get("status") == "unavailable":
        return "degraded", "unavailable", result.get("reason_code")
    # Card advice is held back on purpose in the pilot (spend unknown, or card rules not yet checked).
    # That is not the AI failing, so it must not be reported as a model fallback.
    if name == "credit" and result.get("status") == "unavailable":
        return "degraded", "unavailable", result.get("reason_code") or "credit_input_missing"
    if name == "credit" and (result.get("publication") or {}).get("status") == "withheld":
        return "degraded", "unavailable", "card_rules_not_validated"
    if isinstance(result, dict) and (result.get("fallback_used") or result.get("parse_error")
                                     or result.get("llm_error")):
        return "degraded", "deterministic_fallback", "model_unavailable_or_invalid"
    return "complete", "llm", None


DETERMINISTIC_SECTIONS = {"health"}   # numbers come from the engine; text may still be model-written


def _generic_instrument(name: str, category: str) -> str:
    c = (category or "").lower()
    n = (name or "").lower()
    if "elss" in n or "tax" in c:
        return "Tax-saving equity fund (ELSS)"
    if "midcap" in n or "mid cap" in c:
        return "Mid-cap index fund"
    if "index" in n or "large cap" in c:
        return "Large-cap index fund"
    if "ppf" in n:
        return "Public Provident Fund (PPF)"
    if "liquid" in n or "liquid" in c:
        return "Liquid fund"
    if "nps" in n:
        return "National Pension System (NPS) Tier 1"
    if "gold" in n or "gold" in c:
        return "Gold (sovereign gold bond or gold fund)"
    return category or "Diversified fund"


MARKET_RISK_DISCLAIMER = ("Mutual fund and stock investments are subject to market risks. "
                          "Read all scheme-related documents carefully before investing.")


def _guard_investment(inv: Dict[str, Any], snap: FinanceSnapshot, profile: Dict[str, Any]) -> Dict[str, Any]:
    avail_paise = snap.available_contribution_paise
    if isinstance(inv, dict) and inv.get("disclaimer"):
        inv["disclaimer"] = MARKET_RISK_DISCLAIMER  # one standard line, never a model's own wording

    plan = [dict(p) for p in (inv.get("monthly_sip_plan") or []) if isinstance(p, dict)]
    if not named_products_enabled():
        for p in plan:
            p["instrument"] = _generic_instrument(p.get("instrument", ""), p.get("category", ""))
            p["rationale"] = re.sub(_NAMED, "", str(p.get("rationale", ""))).strip()
    # Parse once into integer minor units. Unknown/invalid amounts never become
    # zero, and fractional paise cannot be published as spendable money.
    explicit_unknown_total = ("total_monthly_investment" in inv and inv["total_monthly_investment"] is None)
    unknown_total = explicit_unknown_total
    try:
        amounts = [rupees_to_paise(p.get("monthly_amount")) for p in plan]
    except MoneyError:
        amounts, unknown_total = [], True
    if not plan and inv.get("total_monthly_investment") != 0:
        unknown_total = True
    total_paise = sum(amounts)
    if avail_paise is None or explicit_unknown_total or (unknown_total and avail_paise > 0):
        plan, amounts, total_paise = [], [], None
    elif avail_paise <= 0:
        plan, amounts, total_paise = [], [], 0
    elif total_paise > avail_paise:                         # defence in depth; engine already caps
        from engines.investment_engine import apportion_rupees
        # Retain the existing whole-rupee plan boundary for whole-rupee inputs;
        # paise-valued plans/caps use the same largest-remainder rule in paise.
        quantum = 100 if avail_paise % 100 == 0 and all(a % 100 == 0 for a in amounts) else 1
        amounts = [a * quantum for a in apportion_rupees(avail_paise // quantum, amounts)]
        total_paise = sum(amounts)
    for p, amount in zip(plan, amounts):
        p["monthly_amount"] = _rupees(amount)
    plan = [p for p, amount in zip(plan, amounts) if amount > 0]

    inv["monthly_sip_plan"] = plan
    inv["total_monthly_investment"] = _rupees(total_paise)
    inv["sip_rounding_rule"] = "Largest remainders; ties use input row order. Integer paise; whole-rupee plans retain their whole-rupee boundary."
    inv["contribution"] = {
        "status": snap.contribution_status,
        "reason": snap.contribution_reason,
        "available_monthly_paise": avail_paise,
        "available_monthly": _rupees(avail_paise),
        "basis": "estimate_from_declared_profile",
    }
    inv["emergency_fund_status"] = {
        "current_months": float(round(Decimal(snap.savings_paise) / snap.expenses_paise, 1)) if snap.expenses_paise else None,
        "target_months": 6,
        "gap_amount": _rupees(snap.emergency_gap_paise),
        "action": ("Build emergency fund first" if snap.emergency_gap_paise > 0
                   else "Emergency fund is adequate"),
    }
    # Income-band tax guesses are not published (FR-005).
    inv["tax_saving_plan"] = {
        "status": "unavailable",
        "reason": "Tax-saving estimates need your tax profile; income-band guesses were removed.",
        "total_tax_saved_annually": None,
    }
    if not named_products_enabled():
        inv["stock_recommendations"] = []
        inv["stock_strategy_note"] = ""
        inv["named_products"] = {"status": "gated",
                                 "reason": "Named stock and fund recommendations are disabled until suitability "
                                           "checks and product data are approved."}
    # lump sums may only come from savings above the emergency target
    max_lump = max(0, (snap.savings_paise - snap.emergency_target_paise) // 100)
    lump = [dict(x) for x in (inv.get("lumpsum_suggestions") or []) if isinstance(x, dict)]
    running = 0
    kept = []
    for x in lump:
        amt = int(x.get("amount", 0) or 0)
        if running + amt <= max_lump:
            if not named_products_enabled():
                x["instrument"] = _generic_instrument(x.get("instrument", ""), x.get("instrument", ""))
            kept.append(x)
            running += amt
    inv["lumpsum_suggestions"] = kept
    # Withhold unvalidated projections; unknown is never a zero balance.
    inv["projection_label"] = "Projection unavailable: explicit inputs and validated assumptions are required."
    # Model-written notes must use the same figures as the plan above.
    allowed = allowed_amounts(snap, [plan, kept, profile], profile, monthly_from_yearly=False)
    for p in plan + kept:
        cleaned, changed, _ = clean_tip_text(p.get("rationale"), snap, allowed)
        if changed:
            p["rationale"] = cleaned or ""
    for key in ("key_advice", "stock_strategy_note"):
        cleaned, changed, investing = clean_tip_text(inv.get(key), snap, allowed)
        if changed:
            inv[key] = cleaned or (invest_line(snap) if investing and key == "key_advice" else "")
    return apply_plan_rules(constrain_investment_output(inv, profile, snapshot=snap), profile)


_NEW_REGIME_TAX_PUSH = re.compile(
    r"\b(80c|80ccd\w*|80d|deductions?|elss|ppf|nps|tax[- ]sav\w*|tax[- ]saver)\b", re.I)
_RISKY_EQUITY = re.compile(r"\b(mid[- ]?caps?|small[- ]?caps?|flexi[- ]?caps?|direct stocks?|single stocks?)\b", re.I)
_LOCKIN_PRODUCTS = re.compile(r"\b(elss|ppf|nps|sovereign gold|sgbs?|mid[- ]?caps?|small[- ]?caps?)\b", re.I)
_LONG_ONLY = re.compile(r"\b(elss|ppf|nps|lock[- ]?in|sovereign gold|sgbs?|long[- ]term|10\+? years|7\+? years)\b", re.I)


def _plan_rule_patterns(profile: Dict[str, Any]) -> List["re.Pattern[str]"]:
    from engines.investment_engine import plan_rules
    rules = plan_rules(profile or {})
    pats = []
    if rules["new_regime"]:
        pats.append(_NEW_REGIME_TAX_PUSH)
    if rules["short_horizon"] or rules["low_risk"]:
        pats.append(_RISKY_EQUITY)
    if rules["short_horizon"]:
        pats.append(_LONG_ONLY)
    return pats


def _drop_conflicting_sentences(text: Any, pats) -> Any:
    if not isinstance(text, str) or not pats:
        return text
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    kept = [p for p in parts if not any(rx.search(p) for rx in pats)]
    return " ".join(kept).strip()


def _summary_plan_rules(s: Dict[str, Any], profile: Dict[str, Any]) -> None:
    """The summary may not contradict the plan's horizon, risk or tax-regime rules either."""
    # "Long-term" alone is too broad for the summary; only the product pushes are dropped there.
    pats = [_LOCKIN_PRODUCTS if rx is _LONG_ONLY else rx for rx in _plan_rule_patterns(profile)]
    if not pats or not isinstance(s, dict):
        return
    for key in ("executive_summary", "personalized_message"):
        if isinstance(s.get(key), str):
            s[key] = _drop_conflicting_sentences(s[key], pats)
    for key in ("top_priorities", "quick_wins"):
        items = s.get(key)
        if isinstance(items, list):
            s[key] = [x for x in items if not any(
                rx.search(x.get("action", "") if isinstance(x, dict) else str(x)) for rx in pats)]


def apply_plan_rules(inv: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
    """No wording may contradict the horizon, risk or tax-regime rules the split follows.

    Short horizon (<3 years): no mid/small caps, lock-ins or long-term pitches.
    Low risk: no mid/small caps or single stocks.  New regime lower (saved Tax
    estimate): no ELSS/PPF/NPS/80C deduction pitches.  The deterministic
    ``plan_notes`` say why.
    """
    if not isinstance(inv, dict):
        return inv
    from engines.investment_engine import plan_notes
    pats = _plan_rule_patterns(profile)
    if pats:
        for key in ("key_advice", "stock_strategy_note"):
            if key in inv:
                inv[key] = _drop_conflicting_sentences(inv.get(key), pats)
        inv["lumpsum_suggestions"] = [
            x for x in (inv.get("lumpsum_suggestions") or [])
            if isinstance(x, dict) and not any(rx.search(f"{x.get('instrument', '')} {x.get('rationale', '')}")
                                               for rx in pats)]
        inv["stock_recommendations"] = [
            x for x in (inv.get("stock_recommendations") or [])
            if isinstance(x, dict) and not any(rx.search(f"{x.get('company', '')} {x.get('sector', '')}")
                                               for rx in pats)]
    inv["plan_notes"] = plan_notes(profile or {})
    return inv


_HEALTH_RESTRICTED = re.compile(
    r"\b(sips?|index fund|mutual funds?|liquid funds?|elss|nps|ppf|80c|80d|80ccd|tax[- ]sav\w*|tax benefits?)\b", re.I)


def _health_action_allowed(text: Any) -> bool:
    """Health gives no fund, SIP or tax-saving instructions; those are Portfolio decisions, gated separately."""
    if not isinstance(text, str):
        return True
    return not (named_product_violation(text) or _HEALTH_RESTRICTED.search(text))


def _scrub_health_actions(h: Dict[str, Any]) -> None:
    for key in ("priority_actions",):
        if isinstance(h.get(key), list):
            kept = [a for a in h[key] if _health_action_allowed(a)]
            if h[key] and not kept:
                # Say why nothing is listed instead of showing an empty action list.
                kept = ["Investing is not shown on this page; Portfolio shows what your monthly position allows."]
            h[key] = kept

    # Every action list in the health payload (warnings, improvement suggestions, anything added later) is scrubbed.
    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "action_steps" and isinstance(v, list):
                    node[k] = [a for a in v if _health_action_allowed(a)]
                else:
                    walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(h)


_EMERGENCY_WORD = re.compile(r"\bemergenc(?:y|ies)\b", re.I)
_WHOLE_MONTHS = re.compile(r"(?<![\d.,])(\d{1,3})(?![\d.,])\s*-?\s*months?\b", re.I)


def emergency_fund_line(snap: FinanceSnapshot) -> Optional[str]:
    """The app's own emergency-fund step, worded from the snapshot (None when nothing is short)."""
    gap = snap.emergency_gap_paise
    if not gap or gap <= 0:
        return None
    if snap.shortfall_paise and snap.shortfall_paise > 0:
        return (f"Your emergency fund is {format_inr(gap)} short of 6 months of expenses. "
                "Start topping it up once your monthly gap is closed.")
    months = months_to_close(gap, snap.reserve_funding_paise)
    if months is None:
        return (f"Your emergency fund is {format_inr(gap)} short of 6 months of expenses. "
                "Top it up once your monthly budget has room.")
    return (f"Set aside {format_inr_whole(snap.reserve_funding_paise)} a month for your emergency fund. "
            f"That closes the {format_inr_whole(gap)} gap to 6 months of expenses in "
            f"{'about 1 month' if months == 1 else f'about {months} months'}.")


def emergency_text_matches(text: Any, snap: FinanceSnapshot) -> bool:
    """True unless model text about the emergency fund quotes an amount or month count the rules don't use."""
    if money_text_problems(text, snap):
        return False
    if not isinstance(text, str) or not _EMERGENCY_WORD.search(text):
        return True
    # The safe-to-invest amount may sit beside the emergency fund ("safe after the emergency-fund top-up").
    paise = [snap.reserve_funding_paise, snap.emergency_gap_paise, snap.emergency_target_paise,
             snap.savings_paise, snap.expenses_paise, snap.available_contribution_paise]
    allowed = {int(round(p / 100)) for p in paise if isinstance(p, int) and p > 0}
    for m in _AMOUNT.finditer(text):
        amt = _amount_to_rupees(m.group(1), m.group(2))
        if amt not in (0, 1) and not any(abs(amt - a) <= 1 for a in allowed):
            return False
    months = {3, 6}
    close = months_to_close(snap.emergency_gap_paise, snap.reserve_funding_paise)
    if close:
        months.add(close)
    return all(int(m.group(1)) in months for m in _WHOLE_MONTHS.finditer(text))


# Words that put a sentence about the emergency fund (or its monthly top-up).
_EF_TOPIC = re.compile(r"\bemergenc(?:y|ies)\b|\bliquid\b|\brainy[- ]day\b|\bcontingency\b|\bsafety net\b"
                       r"|\btop[- ]?ups?\b|\btopping up\b", re.I)
_DEPOSIT_VERB = re.compile(
    r"\b(?:put(?:ting)?|save|saving|set(?:ting)?\s+aside|deposit(?:ing)?|add(?:ing)?|mov(?:e|ing)|"
    r"transfer(?:ring)?|park(?:ing)?|top(?:ping)?[- ]?up|contribut(?:e|ing)|allocat(?:e|ing)|direct(?:ing)?|"
    r"channel(?:ling)?|redirect(?:ing)?|us(?:e|ing))\b", re.I)
_INVEST_NEAR = re.compile(r"\binvest", re.I)
_INTO_FUND = re.compile(r"^\s*(?:a month|per month|/month|monthly|each month|every month)?\s*(?:to|into|in|for|towards?)\b"
                        r"[^.!?]{0,25}?(?:emergenc|liquid|rainy|contingency|safety net|top[- ]?up)", re.I)
_DURATION_BEFORE = re.compile(
    r"(?:\bin|\bwithin|\btakes?|\btaking|\bover|\bnext|\bafter)\s+(?:the\s+next\s+|about\s+|around\s+|roughly\s+|"
    r"approximately\s+|nearly\s+|just\s+|only\s+|under\s+|over\s+|some\s+)?$", re.I)
_DURATION_AFTER = re.compile(r"^\s*(?:to|until you)\s+(?:close|build|fill|reach|complete|fund|finish|get)", re.I)
_YEARS = re.compile(r"(?<![\d.,])(\d{1,2})(?![\d.,])\s*-?\s*years?\b", re.I)


def money_sentence_problems(sentence: Any, snap: Optional[FinanceSnapshot]) -> List[str]:
    """What is wrong with one sentence about the emergency fund, checked against the app's own sums.

    The app sets the monthly top-up and the months it takes; the AI may only put them into
    words. A sentence is wrong when it puts the safe-to-invest amount (or any other amount)
    into the emergency fund instead of the top-up, or gives a different number of months.
    """
    if snap is None or not isinstance(sentence, str) or not _EF_TOPIC.search(sentence):
        return []
    problems: List[str] = []
    top = _rs(snap.reserve_funding_paise) or 0
    safe = _rs(snap.available_contribution_paise) or 0
    near = lambda a, b: bool(b) and abs(a - b) <= 1  # noqa: E731
    fund_ok = {v for v in (top, _rs(snap.emergency_gap_paise), _rs(snap.emergency_target_paise),
                           _rs(snap.savings_paise)) if v}
    if snap.expenses_paise:
        fund_ok |= {_rs(snap.expenses_paise * k) for k in range(1, 13)}
    names_top = any(near(_amount_to_rupees(m.group(1), m.group(2)), top) for m in _AMOUNT.finditer(sentence))
    for m in _AMOUNT.finditer(sentence):
        amt = _amount_to_rupees(m.group(1), m.group(2))
        if amt in (0, 1):
            continue
        before, after = sentence[max(0, m.start() - 40):m.start()], sentence[m.end():m.end() + 40]
        invest_context = bool(_INVEST_NEAR.search(before) or _INVEST_NEAR.search(after))
        if near(amt, safe) and not near(amt, top):
            if not invest_context and not names_top:
                problems.append(f"puts the safe-to-invest amount ₹{amt:,} into the emergency fund")
            continue
        if any(near(amt, v) for v in fund_ok):
            continue
        into_fund = _INTO_FUND.search(after)
        if (into_fund or _DEPOSIT_VERB.search(before[-30:])) and not invest_context:
            problems.append(f"emergency amount ₹{amt:,} is not the app's top-up")
        elif not any(near(amt, v) for v in _core_rupees(snap)) and not invest_context:
            problems.append(f"₹{amt:,} is not one of the app's figures")
    close = months_to_close(snap.emergency_gap_paise, snap.reserve_funding_paise) \
        if snap.emergency_gap_paise and snap.emergency_gap_paise > 0 else None
    for m in _WHOLE_MONTHS.finditer(sentence):
        n = int(m.group(1))
        duration = bool(_DURATION_BEFORE.search(sentence[max(0, m.start() - 30):m.start()])
                        or _DURATION_AFTER.search(sentence[m.end():m.end() + 30]))
        if duration and n != close:
            problems.append(f"says {n} months where the app works out {close}")
        elif not duration and n not in {3, 6} and n != close:
            problems.append(f"quotes {n} months")
    for m in _YEARS.finditer(sentence):
        n = int(m.group(1))
        if not close or abs(n * 12 - close) > 6:
            problems.append(f"says {n} years where the app works out {close} months")
    return problems


def money_text_problems(text: Any, snap: Optional[FinanceSnapshot]) -> List[str]:
    """``money_sentence_problems`` for every sentence of a reply or tip."""
    if not isinstance(text, str) or snap is None:
        return []
    out: List[str] = []
    for line in text.split("\n"):
        for sentence in _SENTENCE_SPLIT.split(line.strip()):
            out += money_sentence_problems(sentence, snap)
    return out


def money_answer_lines(snap: Optional[FinanceSnapshot]) -> List[str]:
    """The app's own sentences for the emergency fund and investing, for the AI to put into words."""
    if snap is None:
        return []
    line = emergency_fund_line(snap)
    return ([line] if line else []) + [invest_line(snap)]


_NO_ANTECEDENT = re.compile(
    r"\b(?:this|that|the same)\s+(?:monthly\s+)?(?:top[- ]?up|amount|deposit|contribution)\b"
    r"|\b(?:continue|keep up|maintain|stick (?:to|with))\s+(?:the|your)\s+(?:monthly\s+)?top[- ]?up\b", re.I)


def _names_top_up(text: Any, snap: FinanceSnapshot) -> bool:
    top = _rs(snap.reserve_funding_paise)
    return isinstance(text, str) and bool(top) and any(
        abs(_amount_to_rupees(m.group(1), m.group(2)) - top) <= 1 for m in _AMOUNT.finditer(text))


def _name_the_top_up(steps: Any, snap: FinanceSnapshot) -> Any:
    """A step like "Continue this top-up for about 12 months" read as the first emergency step
    names no top-up. Replace it with the app's own line, which names the monthly amount."""
    line = emergency_fund_line(snap)
    if not isinstance(steps, list) or not line or not snap.reserve_funding_paise:
        return steps
    out, named = [], False
    for step in steps:
        text = step.get("action") if isinstance(step, dict) else step
        if isinstance(text, str) and _names_top_up(text, snap):
            named = True
        elif isinstance(text, str) and not named and _NO_ANTECEDENT.search(text) and (
                _EF_TOPIC.search(text) or re.search(r"\bgap\b", text, re.I)):
            log.info("emergency step names no top-up: replaced with the app's own line")
            if line not in [(o.get("action") if isinstance(o, dict) else o) for o in out]:
                out.append({**step, "action": line} if isinstance(step, dict) else line)
            named = True
            continue
        out.append(step)
    return out


def _fill_emergency_area(h: Dict[str, Any], snap: FinanceSnapshot) -> None:
    """The emergency card reads "Now X, target Y": fill a blank side from the rules, never a dash."""
    for area in (h.get("improvement_areas") or []):
        if not isinstance(area, dict) or not _EMERGENCY_WORD.search(str(area.get("area") or "")):
            continue
        if not str(area.get("current") or "").strip():
            area["current"] = f"{format_inr(snap.savings_paise or 0)} saved"
        if not str(area.get("target") or "").strip():
            area["target"] = f"{format_inr(snap.emergency_target_paise)} (6 months of expenses)"


def _one_emergency_action(actions: List[Any], snap: FinanceSnapshot) -> List[Any]:
    """Keep one priority action for the emergency-fund top-up: later ones quoting the same
    top-up amount say the same thing again ("₹22,667 a month" twice in a list of five)."""
    top = _rs(snap.reserve_funding_paise)
    out, seen = [], False
    for a in actions:
        text = a.get("action") if isinstance(a, dict) else a
        if isinstance(text, str) and _EMERGENCY_WORD.search(text) and top and any(
                abs(_amount_to_rupees(m.group(1), m.group(2)) - top) <= 1 for m in _AMOUNT.finditer(text)):
            if seen:
                log.info("health priority action dropped: repeats the emergency-fund top-up")
                continue
            seen = True
        out.append(a)
    return out


def _align_emergency_advice(h: Dict[str, Any], snap: FinanceSnapshot) -> None:
    """Model-written emergency-fund steps must use the same top-up and timeline as the rules."""
    line = emergency_fund_line(snap)
    actions = h.get("priority_actions")
    if isinstance(actions, list):
        fixed, placed = [], False
        for a in actions:
            if emergency_text_matches(a, snap):
                fixed.append(a)
            elif line and not placed:
                fixed.append(line)
                placed = True
        h["priority_actions"] = _one_emergency_action(_name_the_top_up(fixed, snap), snap)
    for area in (h.get("improvement_areas") or []):
        if not isinstance(area, dict):
            continue
        steps = area.get("action_steps")
        if isinstance(steps, list):
            kept = [x for x in steps if emergency_text_matches(x, snap)]
            if len(kept) != len(steps) and line and line not in kept:
                kept.insert(0, line)
            area["action_steps"] = _name_the_top_up(kept, snap)
        for key in ("current", "target"):
            if not emergency_text_matches(area.get(key), snap):
                area[key] = (f"{format_inr(snap.emergency_target_paise)} (6 months of expenses)"
                             if key == "target" else
                             f"{format_inr(snap.savings_paise or 0)} saved")


def invest_line(snap: FinanceSnapshot) -> str:
    """The app's own investing step, worded from the checked safe-to-invest amount."""
    safe = snap.available_contribution_paise
    if safe is None:
        return "Add your income and expenses so Advisor can work out how much is safe to invest each month."
    if safe <= 0:
        return ("Hold off on new investments for now. After EMIs and the emergency-fund top-up, "
                "your monthly budget has no room left to invest.")
    return (f"Invest {format_inr_down(safe)} a month. That is the amount Advisor works out as safe "
            "after your EMIs and the emergency-fund top-up.")


def clean_tip_text(text: Any, snap: FinanceSnapshot, allowed: Optional[Set[int]],
                   extra: Optional[Dict[str, Set[int]]] = None) -> Tuple[Any, bool, bool]:
    """Drop the sentences of a model-written tip that the app's figures do not back.

    A sentence goes when it tells the user to invest something other than the safe-to-invest
    amount, quotes an amount that traces to nothing the app worked out (when ``allowed`` is
    given), or promises a goal or timeline. Returns (text or None, changed, dropped_investing).
    """
    if not isinstance(text, str) or not text.strip():
        return text, False, False
    if extra is None and allowed is not None:
        # Tax and goal figures in tips come from the analysis itself (tax plan, goal rows).
        extra = {"tax": allowed, "goal": allowed}
    kept, changed, investing = [], False, False
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        wrong = _wrong_invest_amount(sentence, snap)
        untraced = _unsupported_amounts(sentence, allowed) if allowed is not None else []
        off_topic = [] if sentence.strip() in (invest_line(snap), emergency_fund_line(snap)) \
            else wrong_role_amounts(sentence, snap, extra)
        if wrong or untraced or off_topic or _unchecked_claim(sentence):
            log.warning("tip sentence dropped: investing %s, untraced %s, topic %s", wrong, untraced, off_topic)
            changed = True
            investing = investing or bool(wrong)
            continue
        kept.append(sentence)
    return (" ".join(kept).strip() or None), changed, investing


def align_invest_sentences(text: Any, snap: Optional[FinanceSnapshot]) -> Any:
    """Chat: drop sentences that tell the user to invest something other than the safe amount.

    A sentence that also names the safe amount is kept, because it is usually comparing the two
    ("₹5,000 is more than the ₹2,099 that is safe"). Line breaks and list items are kept.
    If anything was dropped, the app's own investing line is added once at the end.
    """
    if not isinstance(text, str) or snap is None or snap.available_contribution_paise is None:
        return text
    safe = snap.available_contribution_paise
    safe_rs = {int(safe // 100), int(round(safe / 100))}
    def names_safe(sentence: str) -> bool:
        return any(abs(_amount_to_rupees(m.group(1), m.group(2)) - a) <= 1
                   for m in _AMOUNT.finditer(sentence) for a in safe_rs)
    lines, dropped = [], False
    for line in text.split("\n"):
        if not _INVEST_AMOUNT.search(line):
            lines.append(line)
            continue
        prefix = re.match(r"\s*(?:[-*\u2022]|\d+[.)])\s+", line)
        lead = prefix.group(0) if prefix else ""
        kept = []
        for sentence in _SENTENCE_SPLIT.split(line[len(lead):].strip()):
            if _wrong_invest_amount(sentence, snap) and not names_safe(sentence):
                log.warning("chat sentence dropped: investing amount differs from safe-to-invest")
                dropped = True
                continue
            kept.append(sentence)
        if kept:
            lines.append(lead + " ".join(kept))
    out = "\n".join(lines).strip()
    if dropped:
        out = (out + ("\n\n" if out else "") + invest_line(snap)).strip()
    return out


# ── product limits (Dec 16) ────────────────────────────────────────────────
# A product can only take what its rules allow (engines/product_limits.py, the same table the
# SIP plan uses). "Put ₹8,82,000 a month into PPF" goes: PPF takes at most ₹1,50,000 a year.
# A stated tax limit that is larger than the law's (80C ₹1,50,000, 80CCD(1B) ₹50,000) goes too.
_CAPPED_PRODUCT = {
    "ppf": re.compile(r"\bppf\b|\bpublic provident fund\b", re.I),
    "ssy": re.compile(r"\bssy\b|\bsukanya\b", re.I),
}
_DEPOSIT_INTO = re.compile(
    r"\b(?:put|puts|putting|invest\w*|deposit\w*|park\w*|move|moving|send\w*|allocat\w*|add|adding|"
    r"contribut\w*|direct\w*|channel\w*|sips?|transfer\w*|daal\w*|dal\w*|lagao|lagaa?\w*)\b", re.I)
_LIMIT_TALK = re.compile(r"\b(?:cannot|can'?t|can only|at most|maximum|max|limit\w*|caps?|capped|"
                         r"no more than|not more than)\b", re.I)
_MONTHLY = re.compile(r"\b(?:a|per|every|each)\s+month\b|/\s*(?:month|mo)\b|\bmonthly\b|\bmahin[ae]\b|\bp\.?m\.?\b",
                      re.I)
_SEC_80C = re.compile(r"\b(?:section\s*)?80\s*c\b(?!\s*c)", re.I)
_SEC_80CCD1B = re.compile(r"\b80\s*ccd\s*\(?\s*1\s*b\s*\)?", re.I)
_DEDUCTION_TALK = re.compile(r"\b(?:limit|deduction|deduct\w*|cap|max\w*|up to|upto|allows?|claim)\b", re.I)


def product_limit_problems(sentence: Any) -> List[str]:
    """What in one sentence breaks a product's deposit limit or misstates a tax limit."""
    from engines.product_limits import PRODUCT_LIMITS, SECTION_80C_LIMIT, SECTION_80CCD_1B_LIMIT
    if not isinstance(sentence, str) or not sentence.strip():
        return []
    amounts = [_amount_to_rupees(m.group(1), m.group(2)) for m in _AMOUNT.finditer(sentence)]
    if not amounts:
        return []
    problems: List[str] = []
    for key, pattern in _CAPPED_PRODUCT.items():
        item = PRODUCT_LIMITS[key]
        if not pattern.search(sentence) or not _DEPOSIT_INTO.search(sentence) or _LIMIT_TALK.search(sentence):
            continue
        cap = item.monthly_max_rupees if _MONTHLY.search(sentence) else item.annual_max_rupees
        over = [a for a in amounts if a > cap + 1]
        if over:
            problems.append(f"puts ₹{max(over):,} into {item.name}, above its limit of ₹{cap:,}"
                            + (" a month" if _MONTHLY.search(sentence) else " a year"))
    if _DEDUCTION_TALK.search(sentence):
        both = _SEC_80C.search(sentence) and _SEC_80CCD1B.search(sentence)
        if _SEC_80CCD1B.search(sentence) and not both:
            over = [a for a in amounts if a > SECTION_80CCD_1B_LIMIT]
            if over:
                problems.append(f"states the 80CCD(1B) limit as ₹{max(over):,}, not ₹{SECTION_80CCD_1B_LIMIT:,}")
        elif _SEC_80C.search(sentence) and not both:
            over = [a for a in amounts if a > SECTION_80C_LIMIT]
            if over:
                problems.append(f"states the 80C limit as ₹{max(over):,}, not ₹{SECTION_80C_LIMIT:,}")
        elif both:
            over = [a for a in amounts if a > SECTION_80C_LIMIT + SECTION_80CCD_1B_LIMIT]
            if over:
                problems.append(f"states the combined 80C and 80CCD(1B) limit as ₹{max(over):,}")
    return problems


def product_limit_lines(text: Any) -> List[str]:
    """The table's own limit sentence for each capped product or tax section the text names."""
    from engines.product_limits import PRODUCT_LIMITS
    if not isinstance(text, str):
        return []
    out = [PRODUCT_LIMITS[k].note for k, p in _CAPPED_PRODUCT.items() if p.search(text)]
    if _SEC_80CCD1B.search(text) or re.search(r"\bnps\b", text, re.I):
        out.append(PRODUCT_LIMITS["nps"].note)
    if _SEC_80C.search(text) or re.search(r"\belss\b|\bepf\b", text, re.I):
        out.append(PRODUCT_LIMITS["elss"].note)
    return list(dict.fromkeys(out))


def enforce_product_limits(text: Any, question: Any = None) -> Any:
    """Chat: drop sentences that send more to a product than it can take or overstate a tax limit,
    then state the correct limit once. Lines and list items are kept."""
    if not isinstance(text, str):
        return text
    lines, dropped = [], []
    for line in text.split("\n"):
        prefix = re.match(r"\s*(?:[-*•]|\d+[.)])\s+", line)
        lead = prefix.group(0) if prefix else ""
        body = line[len(lead):].strip()
        if not body:
            lines.append(line)
            continue
        kept = []
        for sentence in _SENTENCE_SPLIT.split(body):
            problems = product_limit_problems(sentence)
            if problems:
                log.warning("chat sentence dropped: %s", "; ".join(problems))
                dropped.append(sentence)
                continue
            kept.append(sentence)
        if kept:
            lines.append(lead + " ".join(kept))
    out = "\n".join(lines).strip()
    if not dropped:
        return out
    notes = [n for n in product_limit_lines(" ".join(dropped)) if n not in out]
    tail = " ".join(notes + ["Anything above a product's limit has to go to a different option."])
    return (out + ("\n\n" if out else "") + tail).strip()


# ── every kind of amount (Dec 15) ──────────────────────────────────────────
# A sentence about the emergency fund, EMIs, goals, tax, the budget split or the savings rate may
# only quote that topic's own figures (or the core facts everyone sees). "Put ₹1,200 a month into
# a liquid account for the emergency fund" goes when the rules' top-up is ₹22,667.
_ROLE_WORDS = {
    "emergency": re.compile(r"\bemergenc(?:y|ies)\b|\bliquid\b|\brainy[- ]day\b|\bcontingency\b|\bsafety net\b", re.I),
    "debt": re.compile(r"\bemis?\b|\bloans?\b|\bdebts?\b|\brepay\w*|\boutstanding\b", re.I),
    "goal": re.compile(r"\bgoals?\b", re.I),
    "tax": re.compile(r"\btax\w*|\b80c\b|\b80d\b|\b80ccd\w*|\belss\b|\bnps\b|\bdeduction\w*|\bregime\b|\bhra\b", re.I),
    "budget": re.compile(r"\bneeds\b|\bwants\b|50\s*[/:-]\s*(?:30|20)\s*[/:-]\s*(?:20|30)", re.I),
}
# Fixed limits from the Income Tax Act that tax text may always quote (80C, 80D, 80CCD(1B),
# standard deduction old/new, 87A rebate limits).
_TAX_LIMITS = {150_000, 25_000, 50_000, 75_000, 100_000, 12_500, 60_000, 700_000, 1_200_000, 300_000, 400_000}
_PERCENT = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d+)?)\s*(?:%|per\s*cent|percent)", re.I)
_RATE_WORDS = {
    "savings": re.compile(r"\bsav(?:e|es|ed|ing|ings)\b|\bleft (?:over )?after\b|\bsurplus\b", re.I),
    "debt": re.compile(r"\bemis?\b|\bdebt[- ]to[- ]income\b|\bloan payments?\b", re.I),
}
_UNAVAILABLE_CLAIM = re.compile(
    r"\b(?:investment|investing|contribution|sip|amount to invest)\b[^.!?]{0,60}\b(?:unavailable|not available|unknown)\b"
    r"|\b(?:unavailable|not available|unknown)\b[^.!?]{0,40}\b(?:investment|investing|contribution|sip)\b", re.I)


def _rs(p: Optional[int]) -> Optional[int]:
    return int(round(p / 100)) if isinstance(p, int) else None


def _core_rupees(snap: FinanceSnapshot) -> Set[int]:
    emi = snap.monthly_debt_payment_paise or 0
    vals = [snap.income_paise, snap.expenses_paise, snap.surplus_paise, snap.shortfall_paise, snap.savings_paise,
            snap.investments_paise, snap.available_contribution_paise, snap.reserve_funding_paise,
            snap.emergency_gap_paise, snap.emergency_target_paise, emi or None, snap.debt_balance_paise,
            max(0, snap.surplus_paise - emi) if emi else None]
    out = {_rs(v) for v in vals if isinstance(v, int) and v > 0}
    safe = snap.available_contribution_paise
    if isinstance(safe, int) and safe > 0:
        out.add(int(safe // 100))
    return {v for v in out if v}


def _role_rupees(role: str, snap: FinanceSnapshot, extra: Dict[str, Set[int]]) -> Set[int]:
    if role == "emergency":
        out = set()
        if snap.expenses_paise:
            out |= {_rs(snap.expenses_paise * k) for k in range(1, 13)}
        return out | extra.get("emergency", set())
    if role == "debt":
        return extra.get("debt", set())
    if role == "goal":
        return extra.get("goal", set())
    if role == "tax":
        return _TAX_LIMITS | extra.get("tax", set())
    if role == "budget":
        inc = snap.income_paise or 0
        return {_rs(inc * k // 100) for k in (20, 30, 50, 70, 80)} | extra.get("budget", set())
    return set()


def _percents_ok(sentence: str, snap: FinanceSnapshot) -> bool:
    """A savings-rate or EMI share quoted as a percent must match the app's own figure (±0.5 point)."""
    pcts = [Decimal(m.group(1)) for m in _PERCENT.finditer(sentence)]
    if not pcts or not snap.income_paise:
        return True
    inc = Decimal(snap.income_paise)
    emi = Decimal(snap.monthly_debt_payment_paise or 0)
    targets = {Decimal(x) for x in (5, 10, 15, 20, 25, 30, 35, 40, 50, 60, 70, 80, 100)}
    checks = []
    if _RATE_WORDS["savings"].search(sentence):
        checks.append({(Decimal(snap.surplus_paise) - emi) / inc * 100, Decimal(snap.surplus_paise) / inc * 100})
    if _RATE_WORDS["debt"].search(sentence) and emi:
        checks.append({emi / inc * 100})
    if not checks:
        return True
    real = set().union(*checks)
    return all(p in targets or any(abs(p - r) <= Decimal("0.5") for r in real) for p in pcts)


def wrong_role_amounts(sentence: Any, snap: FinanceSnapshot, extra: Optional[Dict[str, Set[int]]] = None,
                       also: Optional[Set[int]] = None) -> List[Any]:
    """Amounts (or percents) a sentence quotes for a topic that are not that topic's figures.

    ``extra`` maps a topic to figures worked out elsewhere (tax estimate, goal tracking);
    ``also`` holds figures every topic may quote (amounts from the user's own question).
    """
    if not isinstance(sentence, str) or not sentence.strip():
        return []
    extra = extra or {}
    roles = [r for r, rx in _ROLE_WORDS.items() if rx.search(sentence)]
    bad: List[Any] = []
    if roles:
        ok = _core_rupees(snap) | (also or set()) | extra.get("any", set())
        for r in roles:
            ok |= _role_rupees(r, snap, extra)
        for m in _AMOUNT.finditer(sentence):
            amt = _amount_to_rupees(m.group(1), m.group(2))
            if amt not in (0, 1) and not any(abs(amt - a) <= 1 for a in ok):
                bad.append(amt)
    if not _percents_ok(sentence, snap):
        bad.append("percent")
    safe = snap.available_contribution_paise
    if safe is not None and safe > 0 and _UNAVAILABLE_CLAIM.search(sentence):
        bad.append("says investing amount unavailable")
    return bad


def _amounts_in(text: Any) -> Set[int]:
    if not isinstance(text, str):
        return set()
    return {_amount_to_rupees(m.group(1), m.group(2)) for m in _AMOUNT.finditer(text)} | {
        int(n.replace(",", "")) for n in re.findall(r"(?<![\d.])(\d{1,3}(?:,\d{2,3})+|\d{3,})(?![\d.])", text)}


def align_amount_sentences(text: Any, snap: Optional[FinanceSnapshot],
                           extra: Optional[Dict[str, Set[int]]] = None, question: Any = None) -> Any:
    """Chat: drop sentences whose amounts do not match the app's figures for their topic.

    Covers investing (any amount other than safe-to-invest), the emergency fund, EMIs, goals,
    tax, the budget split and the savings rate. Line breaks and list items are kept. When an
    investing or emergency sentence goes, the app's own line for it is added once at the end.
    """
    if not isinstance(text, str) or snap is None:
        return text
    text = align_invest_sentences(text, snap)
    also = _amounts_in(question)
    lines, add_emergency = [], False
    for line in text.split("\n"):
        prefix = re.match(r"\s*(?:[-*•]|\d+[.)])\s+", line)
        lead = prefix.group(0) if prefix else ""
        body = line[len(lead):].strip()
        if not body:
            lines.append(line)
            continue
        kept = []
        for sentence in _SENTENCE_SPLIT.split(body):
            bad = wrong_role_amounts(sentence, snap, extra, also)
            if bad and sentence.strip() == invest_line(snap):
                bad = []
            if bad:
                log.warning("chat sentence dropped: amount(s) %s differ from the app's figures for its topic", bad)
                add_emergency = add_emergency or bool(_ROLE_WORDS["emergency"].search(sentence))
                continue
            kept.append(sentence)
        if kept:
            lines.append(lead + " ".join(kept))
    out = "\n".join(lines).strip()
    eline = emergency_fund_line(snap)
    if add_emergency and eline and eline not in out:
        parts = out.rsplit("\n\n", 1)
        if len(parts) == 2 and parts[1] == invest_line(snap):
            out = f"{parts[0]}\n\n{eline}\n\n{parts[1]}"
        else:
            out = (out + ("\n\n" if out else "") + eline).strip()
    return out


def _clean_tip_list(items: Any, snap: FinanceSnapshot, allowed: Optional[Set[int]],
                    key: str = "action") -> Tuple[Any, bool]:
    """Clean each item of a tip list; an investing tip that goes is replaced by the app's own line once."""
    if not isinstance(items, list):
        return items, False
    out, replace_investing = [], False
    for item in items:
        text = item.get(key) if isinstance(item, dict) else item
        cleaned, changed, investing = clean_tip_text(text, snap, allowed)
        replace_investing = replace_investing or investing
        if not changed:
            out.append(item)
        elif cleaned:
            out.append({**item, key: cleaned} if isinstance(item, dict) else cleaned)
    line = invest_line(snap)
    if replace_investing and not any(line == (i.get(key) if isinstance(i, dict) else i) for i in out):
        out.append(line)
    return out, replace_investing


def _align_health_tips(h: Dict[str, Any], engine_result: Dict[str, Any], snap: FinanceSnapshot,
                       allowed: Optional[Set[int]]) -> None:
    """Every model-written tip on the Health page must use the app's own figures."""
    if h.get("fallback_used") or h.get("parse_error"):
        allowed = None  # rule-written fallback text: only the investing-amount and promise checks apply
    h["priority_actions"], _ = _clean_tip_list(h.get("priority_actions"), snap, allowed)
    strengths, _ = _clean_tip_list(h.get("strengths"), snap, allowed)
    if isinstance(strengths, list):
        h["strengths"] = [x for x in strengths if x != invest_line(snap)]
    for area in (h.get("improvement_areas") or []):
        if not isinstance(area, dict):
            continue
        area["action_steps"], _ = _clean_tip_list(area.get("action_steps"), snap, allowed)
        for key in ("current", "target"):
            cleaned, changed, _ = clean_tip_text(area.get(key), snap, allowed)
            if changed:
                area[key] = cleaned
    # The budget split is the engine's 50/20/30 guide; say how it relates to the monthly plan.
    budget = engine_result.get("budget_suggestion") or {}
    b = h.get("monthly_budget_suggestion")
    if isinstance(b, dict) and budget:
        for k in ("needs", "wants", "savings_investments"):
            if k in budget:
                b[k] = budget[k]
        note = "A general 50/20/30 guide for your income."
        safe = snap.available_contribution_paise
        if snap.shortfall_paise and snap.shortfall_paise > 0:
            note += " Your expenses are above your income right now, so close that gap first."
        elif snap.emergency_gap_paise and snap.emergency_gap_paise > 0 and snap.reserve_funding_paise:
            note += (f" Right now your plan puts {format_inr_whole(snap.reserve_funding_paise)} a month into the "
                     f"emergency fund, and {format_inr_down(max(0, safe or 0))} a month is safe to invest.")
        elif safe is not None:
            note += f" Right now {format_inr_down(max(0, safe))} a month is safe to invest."
        b["note"] = note


def _guard_health(h: Dict[str, Any], engine_result: Dict[str, Any], snap: FinanceSnapshot,
                  allowed: Optional[Set[int]] = None) -> Dict[str, Any]:
    _scrub_health_actions(h)
    _align_emergency_advice(h, snap)
    _align_health_tips(h, engine_result, snap, allowed if allowed is not None
                       else allowed_amounts(snap, [engine_result], {}))
    _fill_emergency_area(h, snap)
    if isinstance(h.get("priority_actions"), list):
        h["priority_actions"] = _one_emergency_action(h["priority_actions"], snap)
    for k in ("overall_score", "grade", "score_basis", "component_scores"):
        if k in engine_result:
            h[k] = engine_result[k]
    if "components" in engine_result:
        h["components"] = engine_result["components"]
    h["raw_metrics"] = engine_result.get("raw_metrics", {})
    h["monthly_surplus"] = _rupees(snap.surplus_paise)
    h["monthly_shortfall"] = _rupees(snap.shortfall_paise)
    if snap.shortfall_paise > 0:
        warns = [w for w in (h.get("detailed_warnings") or []) if isinstance(w, dict)]
        warns.insert(0, {
            "title": "Monthly Deficit",
            "severity": "critical",
            "summary": f"Expenses exceed income by {format_inr(snap.shortfall_paise)} every month.",
            "detail": ("Spending more than you earn drains savings or builds debt. Other suggestions that "
                       "need monthly cash (emergency-fund top-ups, SIPs) only apply once this gap is closed."),
            "impact": "Without a change the gap is paid from savings or borrowing.",
            "action_steps": ["Review your largest recurring expenses.",
                             "Identify what can be reduced or cancelled this month.",
                             "Look for ways to raise income."],
            "timeline": "Immediate",
        })
        h["detailed_warnings"] = warns
    return h


def _guard_rebalance(r: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "status": "unavailable",
        "reason": "Rebalancing advice is not turned on in this pilot, so no drift or reallocation "
                  "advice is shown. Holdings you add on Portfolio are valued there.",
        "needs_rebalancing": False, "drift_analysis": [], "rebalancing_method": "none",
        "rebalancing_actions": [], "tax_impact": "", "next_rebalance_date": "",
        "summary": "Rebalancing advice is not turned on in this pilot.",
    }


def _clean_opportunity(op: Any, snap: FinanceSnapshot, allowed: Set[int]) -> Any:
    """An optimizer idea keeps only sentences and benefit figures the app's own numbers back."""
    if isinstance(op, str):
        cleaned, _, _ = clean_tip_text(op, snap, allowed)
        return cleaned
    if not isinstance(op, dict):
        return op
    op = dict(op)
    for k, v in list(op.items()):
        if isinstance(v, str):
            cleaned, changed, _ = clean_tip_text(v, snap, allowed)
            if changed:
                op[k] = cleaned or ""
        elif isinstance(v, list):
            op[k], _ = _clean_tip_list(v, snap, allowed)
            op[k] = [x for x in op[k] if x != invest_line(snap)] or op[k]
    benefit = op.get("annual_benefit_rupees")
    if isinstance(benefit, (int, float)) and benefit and not any(abs(int(round(benefit)) - a) <= 1 for a in allowed):
        op["annual_benefit_rupees"] = None  # an untraced saving is not shown as a number
    main = op.get("area") or op.get("title") or op.get("description") or op.get("action")
    return op if (main or op.get("optimized_state") or op.get("steps")) else None


def _optimizer_rule_ideas(snap: FinanceSnapshot, profile: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Ideas built only from what the user declared, used when the AI's list is thin."""
    ideas: List[Dict[str, Any]] = []
    invested = (profile or {}).get("existing_investments") or 0
    try:
        invested = float(invested)
    except (TypeError, ValueError):
        invested = 0
    if invested > 0:
        ideas.append({
            "area": "Check whether your mutual funds are direct plans",
            "current_state": f"{format_inr(int(round(invested * 100)))} invested; plan type not recorded",
            "optimized_state": "direct plans, which usually have lower yearly charges than regular plans",
            "annual_benefit_rupees": None, "complexity": "easy",
            "steps": ["Download your consolidated account statement (CAS) from MF Central, CAMS or KFintech",
                      "Look for 'Regular' in each fund's name; 'Direct' plans have lower yearly charges",
                      "Before switching, check any exit load and the gains you would book on the units you sell"],
        })
    if snap.available_contribution_paise and snap.shortfall_paise == 0:
        ideas.append({
            "area": "Raise your monthly investment when your income rises",
            "current_state": f"{format_inr_down(snap.available_contribution_paise)} a month looks available to invest",
            "optimized_state": "a small step-up each year, once the emergency fund is on track",
            "annual_benefit_rupees": None, "complexity": "easy",
            "steps": ["Recheck this page after a salary change",
                      "Raise the amount only if the emergency-fund top-up still fits"],
        })
    return ideas


def _opportunity_key(op: Any) -> str:
    main = op.get("area") or op.get("title") or "" if isinstance(op, dict) else str(op)
    return re.sub(r"[^a-z]+", " ", str(main).lower()).strip()


def _guard_optimizer(o: Dict[str, Any], snap: FinanceSnapshot, allowed: Optional[Set[int]] = None,
                     profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    keep = []
    for op in (o.get("optimization_opportunities") or []):
        if allowed is not None:
            op = _clean_opportunity(op, snap, allowed)
            if op is None:
                continue
        blob = str(op)
        if _TAXY.search(blob):
            continue
        if not named_products_enabled() and _NAMED.search(blob):
            continue
        if snap.shortfall_paise > 0 and _FUND_SWITCH.search(blob):
            continue
        if _PRESUMES.search(blob) or _EXIT_PUSH.search(blob) or _RATE_PROMISE.search(blob):
            continue
        if _REGULAR.search(blob) and not _CHECK_WORDS.search(blob):
            continue  # "you hold regular plans" is not something the profile records
        keep.append(op)
    if profile is not None:
        seen = {_opportunity_key(op) for op in keep}
        for idea in _optimizer_rule_ideas(snap, profile):
            k = _opportunity_key(idea)
            if len(keep) >= 3 and k not in seen:
                break
            if not any(k[:20] and (k[:20] in s or s[:20] in k) for s in seen if s):
                keep.append(idea)
                seen.add(k)
    o["optimization_opportunities"] = keep
    o["tax_saving_suggestions"] = []
    o["total_optimization_value"] = None
    o["tax_status"] = "unavailable"
    o["rebalancing_needed"] = False
    o["rebalancing_actions"] = []
    return o


def _guard_credit(c: Dict[str, Any], snap: FinanceSnapshot) -> Dict[str, Any]:
    c["credit_score_status"] = "known" if snap.credit_score is not None else "unknown"
    from agents.credit_agent import CARD_CALCULATION_VALIDATED, CARD_PUBLICATION_REASON, withheld_reward_estimates
    if not CARD_CALCULATION_VALIDATED:
        # Publication contract: named cards, eligibility and savings are cleared whatever the agent returned.
        # Unknown-spend results keep their own reason; only card-specific text is replaced.
        c["publication"] = {"status": "withheld", "reason": CARD_PUBLICATION_REASON}
        c["recommendations"] = []
        c["reward_estimates"] = withheld_reward_estimates()
        if c.get("status") != "unavailable":
            c["strategy_note"] = CARD_PUBLICATION_REASON
    return c


def _guard_simulation(s: Dict[str, Any], profile: Dict[str, Any], snap: FinanceSnapshot) -> Dict[str, Any]:
    # Legacy trajectories use invented 8/11% rates and templated goal targets.
    # Withhold the whole claim instead of lending it authority with a label.
    return {"kind": "projection", "projection": projection_availability(profile),
            "current_trajectory": None, "optimized_trajectory": None,
            "difference_10yr": None, "difference_20yr": None, "goal_feasibility": [],
            "key_insight": contribution_eligibility(snapshot=snap).reason}


def _emergency_timeline(snap: FinanceSnapshot) -> str:
    """How long the monthly top-up the plan already sets aside takes to fill the gap."""
    months = months_to_close(snap.emergency_gap_paise, snap.reserve_funding_paise)
    if months is None:
        return "once there is room in your monthly budget"
    return "about 1 month" if months == 1 else f"about {months} months"


def deterministic_summary(snap: FinanceSnapshot, inv: Dict[str, Any], health: Dict[str, Any]) -> Dict[str, Any]:
    score = health.get("overall_score")
    grade = health.get("grade", "N/A")
    if snap.shortfall_paise > 0:
        flow = (f"Your monthly expenses exceed your income by {format_inr(snap.shortfall_paise)}. "
                "Closing that gap comes before any new investing.")
    elif snap.available_contribution_paise:
        emi = snap.monthly_debt_payment_paise or 0
        flow = (f"About {format_inr(snap.surplus_paise)} is left each month after everyday expenses"
                + (f", and {format_inr(max(0, snap.surplus_paise - emi))} after EMIs" if emi else "") + ". "
                f"After the emergency-fund top-up and a 10% safety buffer, up to "
                f"{format_inr_down(snap.available_contribution_paise)} a month looks available to invest.")
    elif snap.contribution_status == "unavailable":
        flow = snap.contribution_reason
    else:
        flow = "After your obligations and emergency-fund top-up there is nothing left to invest this month."
    score_txt = f"Your financial health score is {score}/100 ({grade})." if score is not None else ""
    priorities = []
    if snap.shortfall_paise > 0:
        priorities.append({"priority": 1, "action": f"Close the {format_inr(snap.shortfall_paise)} monthly gap "
                           "by reducing spending or raising income", "timeline": "immediate", "impact": "high"})
    if snap.emergency_gap_paise > 0 and snap.shortfall_paise == 0:
        priorities.append({"priority": len(priorities) + 1,
                           "action": f"Build your emergency fund: {format_inr(snap.emergency_gap_paise)} to go",
                           "timeline": _emergency_timeline(snap), "impact": "high"})
    # Only when the EMI really is the missing input: a figure taken from an imported bank month, or another
    # missing profile figure, is explained in the summary text instead.
    if snap.contribution_status == "unavailable" and "monthly_debt_payment" in (snap.missing_inputs or []):
        priorities.append({"priority": len(priorities) + 1,
                           "action": "Add your monthly debt payment so affordability can be calculated",
                           "timeline": "this week", "impact": "high"})
    return {
        "executive_summary": f"{score_txt} {flow}".strip(),
        "health_score": score, "grade": grade,
        "top_priorities": priorities[:3],
        "quick_wins": ["Review recurring subscriptions and fees this month"],
        "personalized_message": "These figures come from the profile you entered; update it any time to refresh them.",
        "narrative_source": "deterministic",
    }


_AMT_SRC = r"(?:rs\.?|inr|₹)\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(lakhs?|lacs?|crores?|cr|k)?\b"
# An amount the text tells the user to invest: "invest / put / allocate (the remaining) Rs X ..."
# or "Rs X ... into / to a SIP / mutual fund / investments".
# Text about the emergency fund is checked against the top-up by _align_emergency_advice, not here.
_NO_EMERGENCY_GAP = r"(?:(?!emergenc)[^.!?]){0,80}?"
_INVEST_AMOUNT = re.compile(
    r"\b(?:invest(?:ing)?|put(?:ting)?|allocat\w*|direct(?:ing)?|channel\w*|sip of|investment of)\s+"
    r"(?:the\s+|your\s+)?(?:remaining\s+|rest\s+of\s+|about\s+|around\s+|roughly\s+)?" + _AMT_SRC
    + r"(?![0-9,])(?![^.!?]{0,60}\bemergenc)"
    + r"|" + _AMT_SRC + r"(?![0-9,])" + _NO_EMERGENCY_GAP + r"\b(?:into|in|to|towards?|for)\s+(?:an?\s+|your\s+|the\s+)?"
    r"(?:sip|systematic investment|mutual funds?|index funds?|equity|investments?|investing)\b",
    re.IGNORECASE)


def _wrong_invest_amount(text: Any, snap: FinanceSnapshot) -> List[int]:
    """Amounts the text tells the user to invest that are not the checked safe-to-invest amount.

    The app works out one monthly amount that is safe to invest after debt payments, the
    emergency top-up and the buffer. Telling the user to invest any other figure contradicts
    it (e.g. "put the remaining Rs 13,000 into a SIP" when only Rs 2,100 is safe).
    """
    if not isinstance(text, str):
        return []
    safe = snap.available_contribution_paise
    safe_rs = {int(round(safe / 100)), int(round(safe * 12 / 100))} if safe is not None else set()
    bad = []
    for m in _INVEST_AMOUNT.finditer(text):
        num, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        amt = _amount_to_rupees(num, unit)
        if amt in (0, 1):
            continue
        if not any(abs(amt - a) <= 1 for a in safe_rs):
            bad.append(amt)
    return bad


def drop_wrong_invest_amount_sentences(text: Any, snap: FinanceSnapshot) -> Any:
    if not isinstance(text, str):
        return text
    kept = []
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        bad = _wrong_invest_amount(sentence, snap)
        if bad:
            log.warning("summary sentence dropped: investing amount(s) %s differ from safe-to-invest", bad)
            continue
        kept.append(sentence)
    return " ".join(kept).strip() or None


def drop_wrong_role_sentences(text: Any, snap: FinanceSnapshot, allowed: Set[int]) -> Any:
    """Summary text: drop sentences quoting a topic amount (emergency, EMI, budget, rate) the rules don't use."""
    if not isinstance(text, str):
        return text
    kept = []
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        bad = wrong_role_amounts(sentence, snap, {"tax": allowed, "goal": allowed})
        if bad:
            log.warning("summary sentence dropped: topic amount(s) %s differ from the app's figures", bad)
            continue
        kept.append(sentence)
    return " ".join(kept).strip() or None


def _trim_unsupported_amounts(s: Dict[str, Any], allowed: Set[int], snap: FinanceSnapshot) -> int:
    """Drop only the sentences or list items that quote an untraceable amount. Returns how many."""
    dropped = 0
    for key in ("executive_summary", "personalized_message"):
        before = s.get(key)
        after = drop_wrong_role_sentences(drop_wrong_invest_amount_sentences(
            drop_goal_promise_sentences(drop_unsupported_amount_sentences(before, allowed, snap)), snap),
            snap, allowed)
        if after != before:
            dropped += 1
            if after is None:
                s.pop(key, None)  # nothing left: the caller's empty-summary check falls back
            else:
                s[key] = after
    for key in ("top_priorities", "quick_wins"):
        items = s.get(key)
        if not isinstance(items, list):
            continue
        keep = []
        for item in items:
            text = item.get("action") if isinstance(item, dict) else item
            if isinstance(text, str) and narrative_violation(text, allowed, snap) == "unsupported_amount":
                log.warning("summary %s item dropped: unsupported amount(s) %s", key,
                            _unsupported_amounts(text, allowed))
                dropped += 1
                continue
            if isinstance(text, str) and _wrong_invest_amount(text, snap):
                log.warning("summary %s item dropped: investing amount(s) %s differ from safe-to-invest", key,
                            _wrong_invest_amount(text, snap))
                dropped += 1
                continue
            if isinstance(text, str) and wrong_role_amounts(text, snap, {"tax": allowed, "goal": allowed}):
                log.warning("summary %s item dropped: topic amount(s) %s differ from the app's figures", key,
                            wrong_role_amounts(text, snap, {"tax": allowed, "goal": allowed}))
                dropped += 1
                continue
            if isinstance(text, str) and _unchecked_claim(text):
                log.warning("summary %s item dropped: unchecked goal, timing or credit claim", key)
                dropped += 1
                continue
            keep.append(item)
        s[key] = keep
    return dropped


_CORE_PRIORITY_WORDS = (("shortfall", ("shortfall", "monthly gap", "close the", "expenses exceed", "overspend")),
                        ("emergency", ("emergency",)))


def _core_priorities_first(s: Dict[str, Any], det: Dict[str, Any], snap: FinanceSnapshot) -> None:
    """Closing a monthly gap and building the emergency fund outrank everything else.

    The model may drop them or rank something minor above them; put the rule-based
    item first (or move the model's own wording of it there), then the rest, at most three.
    """
    items = [p for p in (s.get("top_priorities") or []) if p]
    text = lambda p: (p.get("action") if isinstance(p, dict) else p) or ""
    front = []
    for kind, words in _CORE_PRIORITY_WORDS:
        if kind == "shortfall" and snap.shortfall_paise <= 0:
            continue
        if kind == "emergency" and not (snap.emergency_gap_paise and snap.emergency_gap_paise > 0
                                        and snap.shortfall_paise <= 0):
            continue
        match = next((p for p in items if any(w in text(p).lower() for w in words)), None)
        if match is not None:
            items.remove(match)
            front.append(match)
        else:
            det_item = next((p for p in det.get("top_priorities") or []
                             if any(w in text(p).lower() for w in words)), None)
            if det_item:
                front.append(dict(det_item))
    ordered = (front + items)[:3]
    for i, p in enumerate(ordered, 1):
        if isinstance(p, dict):
            p["priority"] = i
    s["top_priorities"] = ordered


_STEP_THEMES = (
    ("emergency", re.compile(r"\b(emergency|reserve|rainy[- ]day)\b", re.I)),
    ("deficit", re.compile(r"\b(monthly gap|shortfall|deficit|exceed)\b", re.I)),
    ("debt", re.compile(r"\b(emi|loan|debt)\b", re.I)),
    ("invest", re.compile(r"\b(sip|invest(ing|ment)?|safe to invest)\b", re.I)),
    ("insurance", re.compile(r"\b(insurance|cover|term plan)\b", re.I)),
    ("spending", re.compile(r"\b(subscriptions?|spending|expenses?|budget|fees)\b", re.I)),
    ("credit", re.compile(r"\b(credit score|credit report|cibil)\b", re.I)),
    ("goals", re.compile(r"\bgoals?\b", re.I)),
)


def step_theme(item: Any) -> str:
    """One theme per step, so the same advice is not listed twice in different words."""
    text = item.get("action") or item.get("title") or item.get("text") or "" if isinstance(item, dict) else str(item or "")
    hits = [(m.start(), name) for name, rx in _STEP_THEMES for m in [rx.search(str(text))] if m]
    if hits:
        return min(hits)[1]  # the theme named first is what the step is about
    return re.sub(r"[^a-z]+", " ", str(text).lower()).strip()[:40]


def dedupe_steps(s: Dict[str, Any]) -> None:
    """Top priorities keep one step per theme; a quick win that repeats a priority's theme is dropped."""
    seen: Set[str] = set()
    prios = []
    for p in s.get("top_priorities") or []:
        t = step_theme(p)
        if t and t in seen:
            continue
        seen.add(t)
        prios.append(p)
    for i, p in enumerate(prios, 1):
        if isinstance(p, dict):
            p["priority"] = i
    s["top_priorities"] = prios
    wins = []
    for w in s.get("quick_wins") or []:
        t = step_theme(w)
        if t and t in seen:
            continue
        seen.add(t)
        wins.append(w)
    s["quick_wins"] = wins


def _surplus_after_emi(text: Any, snap: FinanceSnapshot) -> Any:
    """'A surplus of ₹33,000' is before EMIs; say what is left after them too."""
    if not isinstance(text, str) or not snap.monthly_debt_payment_paise or not snap.surplus_paise:
        return text
    digits = lambda p: format_inr(p).split()[-1].lstrip("₹")
    before, after = digits(snap.surplus_paise), digits(max(0, snap.surplus_paise - snap.monthly_debt_payment_paise))
    if re.search(r"(₹|Rs\.?)\s?" + re.escape(after) + r"\b", text):
        return text
    m = re.search(r"(₹|Rs\.?)\s?" + re.escape(before) + r"\b", text)
    if not m:
        return text
    emi = digits(snap.monthly_debt_payment_paise)
    # A sentence of its own right after the one that names the amount, so the AI's wording is left whole.
    end = re.search(r"[.!?](\s|$)", text[m.end():])
    cut = m.end() + end.end() if end else len(text)
    note = f"That is before your ₹{emi} EMI; after it, about ₹{after} is left."
    head = text[:cut].rstrip()
    if not end:
        head += "."
    return head + " " + note + ((" " + text[cut:].lstrip()) if text[cut:].strip() else "")


def _guard_summary(s: Dict[str, Any], snap: FinanceSnapshot, results: Dict[str, Any],
                   allowed: Set[int], section_notes: Dict[str, Any]) -> Dict[str, Any]:
    health = results.get("health", {})
    inv = results.get("investment", {})
    reason = s.get("narrative_rejected")
    if not (s.get("fallback_used") or s.get("parse_error")):
        trimmed = _trim_unsupported_amounts(s, allowed, snap)
        if trimmed:
            section_notes["sentences_dropped"] = trimmed
            if not s.get("executive_summary"):
                reason = reason or "unsupported_amount"
            else:
                det = deterministic_summary(snap, inv, health)
                for key in ("top_priorities", "quick_wins", "personalized_message"):
                    if not s.get(key):
                        s[key] = det.get(key) or ([] if key != "personalized_message" else "")
        if s.get("executive_summary"):
            _core_priorities_first(s, deterministic_summary(snap, inv, health), snap)
    texts: List[Any] = [s.get("executive_summary"), s.get("personalized_message")]
    texts += [p.get("action") if isinstance(p, dict) else p for p in (s.get("top_priorities") or [])]
    texts += list(s.get("quick_wins") or [])
    for t in texts:
        reason = reason or narrative_violation(t, allowed, snap)
    if s.get("fallback_used") or s.get("parse_error"):
        det = deterministic_summary(snap, inv, health)
        # fallback text from the agent is not trusted for amounts either
        reason = reason or None
        s.update({k: v for k, v in det.items() if k in ("executive_summary", "top_priorities", "quick_wins",
                                                        "personalized_message")})
        s["narrative_source"] = "deterministic_fallback"
    elif reason:
        det = deterministic_summary(snap, inv, health)
        s.update({k: v for k, v in det.items() if k in ("executive_summary", "top_priorities", "quick_wins",
                                                        "personalized_message")})
        s["narrative_source"] = "deterministic_after_rejection"
        s["narrative_rejected"] = reason
        section_notes["narrative_rejected"] = reason
    else:
        s["narrative_source"] = "model_validated"
    dedupe_steps(s)
    s["executive_summary"] = _surplus_after_emi(s.get("executive_summary"), snap)
    s["health_score"] = health.get("overall_score")
    s["grade"] = health.get("grade", "N/A")
    s["key_numbers"] = {
        "monthly_surplus": _rupees(snap.surplus_paise),
        "monthly_shortfall": _rupees(snap.shortfall_paise),
        "recommended_sip": inv.get("total_monthly_investment"),
        "emergency_fund_gap": _rupees(snap.emergency_gap_paise),
        "best_credit_card": (results.get("credit", {}).get("recommendations") or [{}])[0].get("card_name", "")
                            if results.get("credit") else "",
        "annual_tax_saving": None,
        "projected_corpus_10yr": inv.get("projected_corpus_10yr"),
    }
    return s


# ── goal tracking (pilot preview) ──────────────────────────────────────────

# Words that say things are on track. With goal tracking on and a goal short each month (or past its
# date), such a sentence would contradict the checked goal status, whoever wrote it (rules or model).
_ON_TRACK_CLAIM = re.compile(r"\bon\s+(?:the\s+)?(?:right\s+|correct\s+|good\s+)?track\b|\bright\s+track\b", re.I)
GOAL_CHECK_LEAD = "Goal check:"


def goal_gap_sentence(tracking: Optional[Dict[str, Any]]) -> Optional[str]:
    """One plain sentence from the checked goal tracking, or None when no goal is short or past its date.

    Figures are the tracking's own whole-rupee amounts in Indian digit grouping. Nothing is promised.
    """
    from engines.goal_tracking import DATE_PASSED, NEEDS_MORE, inr
    goals = (tracking or {}).get("goals") or []
    short = [g for g in goals if g.get("status") == NEEDS_MORE]
    passed = [g for g in goals if g.get("status") == DATE_PASSED]
    if not short and not passed:
        return None
    total = len(goals)

    def who(count: int) -> str:
        return "your saved goal" if total == 1 else f"{count} of your {total} saved goals"

    parts = []
    if short:
        gap = sum(int(g.get("more_needed_monthly_paise") or 0) for g in short)
        one = len(short) == 1
        parts.append(f"{who(len(short))} {'needs' if one else 'need'} {inr(gap)} more a month"
                     f"{'' if one else ' in total'} than your safe-to-invest amount leaves for {'it' if one else 'them'}")
    if passed:
        one = len(passed) == 1
        if parts:
            parts.append(f"{len(passed)} {'is' if one else 'are'} past {'its' if one else 'their'} target date")
        else:
            parts.append(f"{who(len(passed))} {'is' if one else 'are'} past {'its' if one else 'their'} target date "
                         "with money still to set aside")
    return f"{GOAL_CHECK_LEAD} " + ", and ".join(parts) + "."


def _goal_line(text: str, drop_on_track: bool) -> bool:
    return text.startswith(GOAL_CHECK_LEAD) or (drop_on_track and bool(_ON_TRACK_CLAIM.search(text)))


def _without_goal_lines(text: Any, drop_on_track: bool) -> Any:
    """Drop an earlier goal-check sentence and, when a goal is short, any sentence saying things are on track.

    Text with nothing to drop is returned exactly as it was.
    """
    if not isinstance(text, str) or not (GOAL_CHECK_LEAD in text or (drop_on_track and _ON_TRACK_CLAIM.search(text))):
        return text
    kept = []
    for sentence in _SENTENCE_SPLIT.split(text.strip()):
        if _goal_line(sentence, drop_on_track):
            if not sentence.startswith(GOAL_CHECK_LEAD):
                log.warning("sentence dropped: says things are on track while a saved goal needs more each month")
            continue
        kept.append(sentence)
    return " ".join(kept).strip()


def _scrub_goal_claims(node: Any, drop_on_track: bool) -> Any:
    """Every text in a section: list items that claim on track go; in other texts only that sentence goes."""
    if isinstance(node, dict):
        return {key: (_without_goal_lines(value, drop_on_track) if isinstance(value, str)
                      else _scrub_goal_claims(value, drop_on_track)) for key, value in node.items()}
    if isinstance(node, list):
        out = []
        for item in node:
            text = item.get("action") if isinstance(item, dict) else item
            if isinstance(text, str) and _goal_line(text, drop_on_track):
                continue
            out.append(item if isinstance(item, str) else _scrub_goal_claims(item, drop_on_track))
        return out
    return node


def apply_goal_tracking(results: Dict[str, Any], tracking: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Keep Summary and Health in line with the checked goal tracking (pilot preview only).

    ``tracking`` is ``goal_tracking_service.checked_summary``: None when goal tracking is off or there are
    no saved goals, and then nothing changes. When a goal needs more each month or its date has passed,
    any sentence (rule-written or model-written) saying things are on track is dropped and one checked
    goal-check sentence is added. Applying it again replaces the earlier goal-check sentence.
    """
    if not tracking or not isinstance(results, dict):
        return results
    sentence = goal_gap_sentence(tracking)
    out = dict(results)
    for name in ("summary", "health"):
        section = out.get(name)
        if not isinstance(section, dict):
            continue
        section = _scrub_goal_claims(section, drop_on_track=sentence is not None)
        for i, item in enumerate(section.get("top_priorities") or [], 1):
            if isinstance(item, dict) and "priority" in item:
                item["priority"] = i
        if sentence:
            if name == "summary":
                text = section.get("executive_summary")
                section["executive_summary"] = (f"{text} {sentence}".strip()
                                                if isinstance(text, str) and text.strip() else sentence)
            else:
                section["priority_actions"] = list(section.get("priority_actions") or []) + [sentence]
        out[name] = section
    return out


NO_PLAN_GOALS_SENTENCE = ("Your profile lists goals, but none are added in Plan yet, "
                          "so Advisor has not checked them.")
_GOAL_WORD = re.compile(r"\bgoals?\b", re.IGNORECASE)


def _without_goal_mentions(text: Any) -> Tuple[Any, bool]:
    """The text without sentences that mention goals; and whether any went. Unchanged text is returned as is."""
    if not isinstance(text, str) or not _GOAL_WORD.search(text):
        return text, False
    kept = [x for x in _SENTENCE_SPLIT.split(text.strip())
            if not _GOAL_WORD.search(x) or x.startswith(NO_PLAN_GOALS_SENTENCE[:30])]
    return " ".join(kept).strip(), True


def apply_no_plan_goals(results: Dict[str, Any]) -> Dict[str, Any]:
    """Summary text may not speak of goals as if they were set up when Plan has none (pilot preview).

    The profile can list goals (a car, retirement) while the Plan tab has no saved goal, so nothing about
    them is checked. Sentences in the summary's own text that mention goals are dropped, and one plain
    sentence says they are not added in Plan yet. Applying it again changes nothing more.
    """
    if not isinstance(results, dict) or not isinstance(results.get("summary"), dict):
        return results
    section = dict(results["summary"])
    dropped = False
    for key in ("executive_summary", "personalized_message"):
        text, went = _without_goal_mentions(section.get(key))
        if went:
            dropped = True
            section[key] = text
            log.warning("summary %s: goal sentence dropped, no goals saved in Plan", key)
    if not dropped:
        return results
    message = (section.get("personalized_message") or "").strip()
    if NO_PLAN_GOALS_SENTENCE not in message:
        section["personalized_message"] = f"{message} {NO_PLAN_GOALS_SENTENCE}".strip()
    if not (section.get("executive_summary") or "").strip():
        section["executive_summary"] = results["summary"].get("executive_summary")  # never leave it empty
    out = dict(results)
    out["summary"] = section
    return out


# ── public entry ───────────────────────────────────────────────────────────

def guard_allocation(canonical: Dict[str, Any], model_output: Any = None) -> Dict[str, Any]:
    """Allocation owns all facts. Model output has no publication authority.

    No free-text narrative is rendered until a separately evaluated structured
    explanation contract exists; arbitrary fields and named products are discarded.
    """
    from copy import deepcopy
    from backend.core.feature_flags import allocation_public_eligible
    result = deepcopy(canonical)
    result["narrative_status"] = "unavailable" if model_output is None else "rejected"
    result["public_eligible"] = allocation_public_eligible()
    result["named_products_eligible"] = named_products_enabled() and result["public_eligible"]
    return result


def saved_section_view(name, result, eligibility):
    """Publication-only copy: never rerun engines or rewrite historical facts."""
    from copy import deepcopy
    view = withhold_unsupported_projections(constrain_narratives(deepcopy(result), eligibility))
    if not isinstance(view, dict):
        return view
    if name == "investment":
        # Reuse the existing investment publication gate, not a new allocation.
        view = constrain_investment_output(view, {
            "available_monthly_contribution": (Decimal(eligibility.available_paise) / 100
                                                if eligibility.available_paise is not None else None),
            "contribution_reason": eligibility.reason})
    if not eligibility.eligible:
        if name == "summary" and isinstance(view.get("key_numbers"), dict):
            numbers = view["key_numbers"]
            if eligibility.available_paise is None or numbers.get("recommended_sip", 0) is not None:
                numbers["recommended_sip"] = 0 if eligibility.available_paise == 0 else None
        if name == "investment" and eligibility.available_paise is None:
            view["total_monthly_investment"] = None
    if name == "simulation":
        view = {"kind": "projection", "projection": projection_availability({}),
                "current_trajectory": None, "optimized_trajectory": None,
                "difference_10yr": None, "difference_20yr": None, "goal_feasibility": [],
                "key_insight": eligibility.reason}
    elif name == "summary":
        view["projection"] = projection_availability({})
    return view


def enforce(results: Dict[str, Any], errors: Dict[str, Any], snapshot: FinanceSnapshot,
            agent_profile: Dict[str, Any], engine_health: Optional[Dict[str, Any]]
            ) -> Tuple[Dict[str, Any], Dict[str, Any], str]:
    """Return (results, section_status, overall_status)."""
    results = {k: (dict(v) if isinstance(v, dict) else v) for k, v in results.items()}
    section_status: Dict[str, Any] = {}

    for name, res in results.items():
        status, source, reason = _section_source(name, res if isinstance(res, dict) else {}, errors)
        section_status[name] = {"status": status, "source": source, "reason": reason}

    tip_allowed = allowed_amounts(snapshot, [engine_health or {}, snapshot.to_dict()], agent_profile,
                                  monthly_from_yearly=False)
    if "health" in results and engine_health is not None and section_status["health"]["status"] != "failed":
        results["health"] = _guard_health(results["health"], engine_health, snapshot, tip_allowed)
    elif "health" in results and engine_health is not None:
        # The engine is deterministic: a failed agent still yields engine numbers.
        results["health"] = _guard_health(results["health"], engine_health, snapshot, tip_allowed)
        section_status["health"] = {"status": "degraded", "source": "deterministic", "reason": "agent_error"}

    if "investment" in results and section_status["investment"]["status"] != "failed":
        results["investment"] = _guard_investment(results["investment"], snapshot, agent_profile)
    elif "investment" in results:
        results["investment"] = _guard_investment({"monthly_sip_plan": []}, snapshot, agent_profile)
        section_status["investment"] = {"status": "degraded", "source": "deterministic", "reason": "agent_error"}
    if "rebalance" in results:
        results["rebalance"] = _guard_rebalance(results["rebalance"])
        section_status["rebalance"] = {"status": "complete", "source": "unavailable",
                                       "reason": "rebalancing_not_enabled"}
    if "optimizer" in results:
        results["optimizer"] = _guard_optimizer(results["optimizer"], snapshot, tip_allowed, agent_profile)
    if "credit" in results:
        results["credit"] = _guard_credit(results["credit"], snapshot)
    if "simulation" in results:
        results["simulation"] = _guard_simulation(results["simulation"], agent_profile, snapshot)
        if section_status["simulation"]["status"] != "failed":
            section_status["simulation"] = {
                "status": "degraded", "source": "unavailable",
                "reason": "projection_inputs_or_validated_assumptions_missing"}

    if "summary" in results:
        det_parts = [results.get("health", {}), results.get("investment", {}), snapshot.to_dict()]
        allowed = allowed_amounts(snapshot, det_parts, agent_profile)
        notes: Dict[str, Any] = {}
        results["summary"] = _guard_summary(results["summary"], snapshot, results, allowed, notes)
        _summary_plan_rules(results["summary"], agent_profile)
        results["summary"]["projection"] = projection_availability(agent_profile)
        if notes:
            section_status["summary"]["narrative"] = notes
        if results["summary"].get("narrative_source", "").startswith("deterministic"):
            section_status["summary"]["status"] = "degraded"
            section_status["summary"]["source"] = "deterministic_fallback"

    for name in list(results):
        results[name] = _scrub_safe_claims(results[name], snapshot)

    eligibility = contribution_eligibility(snapshot=snapshot)
    for name, result in results.items():
        guarded = withhold_unsupported_projections(constrain_narratives(result, eligibility))
        if guarded != result:
            section_status[name].setdefault("narrative", {"narrative_rejected": "publication_constraints"})
            if section_status[name]["status"] == "complete":
                section_status[name].update(status="degraded", source="deterministic_fallback")
        results[name] = guarded

    statuses = [v["status"] for v in section_status.values()]
    if not statuses:
        overall = "failed"
    elif all(s == "failed" for s in statuses):
        overall = "failed"
    elif any(s == "failed" for s in statuses):
        overall = "partial"
    elif any(s == "degraded" for s in statuses):
        overall = "degraded"
    else:
        overall = "complete"
    return results, section_status, overall

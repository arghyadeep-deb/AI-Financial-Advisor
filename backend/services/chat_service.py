"""Chat (T110 / FR-007).

* One logical turn per ``client_message_id``: a retry returns the stored turn
  (or resumes a turn whose reply never arrived) instead of adding a second
  user message.  Enforced by a DB unique constraint, so it holds under races.
* Context comes from the canonical ``FinanceSnapshot`` and the latest stored
  analysis sections; the model cannot change those values.
* Provider outage => deterministic reply built from the snapshot, flagged
  ``degraded``.  A model reply that contradicts the facts (surplus claimed
  during a deficit, a SIP amount recommended when none is affordable) is
  replaced by the same deterministic reply.
"""
from backend.core.money import rs
from decimal import Decimal
import logging
import re
import time
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import Any, Dict, Generator, Optional

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.core.money import format_inr, format_inr_down, format_inr_whole, months_to_close
from backend.core.telemetry import traceable
from backend.models.models import Message, Thread
from backend.services import output_guard
from backend.services.analysis_service import AnalysisService
from engines.cashflow import FinanceSnapshot
from engines.advice import contribution_eligibility, incompatible_instruction, unsupported_projection
from memory.conversation_memory import ConversationMemory
from utils.llm_brain import ProviderUnavailable, StreamInterrupted, call_llm, stream_llm
from backend.services.consent_service import allowed as consent_allowed
from backend.services.credit import shown_score
from engines.credit_bands import band_phrase, bands_text

CREDIT_BANDS_LINE = bands_text()

log = logging.getLogger("advisor.chat")


IN_FLIGHT_SECONDS = 30.0     # a user turn younger than this with no reply is presumed still being answered


@dataclass
class Turn:
    replay: Optional[str] = None            # stored assistant reply for this client_message_id
    replay_status: str = "ok"
    user_message_recorded: bool = False
    thread_id: Optional[int] = None         # set when the turn resolved to an earlier thread


def snapshot_figures(snap):
    """Facts supplied to the reply, not claims of independently verified finances."""
    if snap is None:
        return []
    observed = snap.coverage.startswith('observed_ledger')
    source = 'observed_ledger' if observed else 'declared_profile'
    status = 'checked' if observed and not any(flag in snap.coverage for flag in
                                               ('partial_or_unverified', 'stale_sources')) else 'unverified'
    facts = []
    for label, value in [
        ('Monthly income', snap.income_paise), ('Monthly expenses', snap.expenses_paise),
        ('Monthly shortfall', snap.shortfall_paise), ('Monthly surplus', snap.surplus_paise),
        ('Emergency fund gap', snap.emergency_gap_paise),
        ('Available to invest/month', snap.available_contribution_paise),
    ]:
        field_source, field_status = source, status
        if label == 'Emergency fund gap':
            field_source, field_status = 'declared_profile', 'unverified'
            if observed and snap.profile_revision is None:
                value = None
        facts.append({'label': label, 'value': format(Decimal(value) / 100, '.2f') if value is not None else 'unknown',
                      'unit': 'INR', 'source': field_source,
                      'status': field_status if value is not None else 'unknown', 'as_of': snap.as_of})
    facts.append({'label': 'Credit score', 'value': str(snap.credit_score) if snap.credit_score is not None else 'unknown',
                  'source': 'declared_profile', 'status': 'unverified' if snap.credit_score is not None else 'unknown',
                  'band': band_phrase(snap.credit_score) or None})
    return facts


_BEFORE_RESERVES_Q = re.compile(
    r"before\s+(the\s+)?(reserve|reserves|emergency|top[- ]?up|buffer)|"
    r"after\s+(expenses|spending|debt|emis?|loans?)|left\s+(over\s+)?(after|before)|"
    r"how\s+much\s+(is\s+)?(left|remain\w*)|remain\w*", re.I)


def before_reserves_reply(user_name: str, snap: FinanceSnapshot, reason: str = "provider") -> str:
    """Answer 'what is left before reserves' from the same ledger rows the Dashboard shows (rules-only)."""
    if snap.monthly_debt_payment_paise is None and (snap.debt_balance_paise or 0) > 0:
        return ("Rules-only answer: I can't work out what is left before reserves, because a debt balance is "
                "recorded but the monthly payment is not. Add your monthly debt payment in Profile.")
    debt = snap.monthly_debt_payment_paise or 0
    before = snap.income_paise - snap.expenses_paise - debt
    total = format_inr(abs(before)) if before >= 0 else f"-{format_inr(abs(before))}"
    why = ("because AI explanations are off in your privacy settings" if reason == "consent_off"
           else "because the AI is unavailable right now")
    return (f"Rules-only answer, {user_name}, {why}. Before the emergency-fund "
            f"top-up and buffer: income {format_inr(snap.income_paise)} minus expenses "
            f"{format_inr(snap.expenses_paise)} minus debt payments {format_inr(debt)} = {total}. "
            f"The top-up ({format_inr(snap.reserve_funding_paise or 0)}) and the 10% buffer come after this figure. "
            "Source: your saved profile, declared figures and not verified against bank records.")


_SCORE_Q = re.compile(r"score|health|grade|rating|how\s+am\s+i\s+doing|how\s+(good|bad|healthy)", re.I)

_COMPONENT_NAMES = (
    ('savings_rate', 'Left after expenses and EMIs'),
    ('emergency_fund', 'Emergency fund'),
    ('debt_ratio', 'EMIs against income'),
    ('investment_rate', 'Investments held so far'),
    ('credit_score', 'Credit score'),
)


def score_explanation(health: Optional[dict]) -> str:
    """Plain breakdown of the latest health score: each part, its points and the biggest gap.

    ``health['credit_shown']``, when present, is the score the Credit page shows (services/credit.py), so a
    dated score that is not on the profile is named instead of being called unknown.
    """
    if not health or health.get("overall_score") is None:
        return ""
    components = health.get("components") or {}
    shown = health.get("credit_shown") or {}
    parts, gaps = [], []
    for key, name in _COMPONENT_NAMES:
        item = components.get(key) or {}
        if item.get("score") is None:
            if item and key == "credit_score" and shown.get("score") is not None:
                band = f", {shown['band']['label']} band" if shown.get("band") else ""
                parts.append(f"{name}: not scored, because your Credit page score ({shown['score']}{band}) "
                             "is not on your profile")
            elif item:
                parts.append(f"{name}: not scored yet ({item.get('value', 'unknown')})")
            continue
        band = f", {item['band']} band" if key == "credit_score" and item.get("band") else ""
        parts.append(f"{name}: {item.get('value')}{band} ({item['score']}/{item['max']})")
        gaps.append((item["max"] - item["score"], name, item.get("benchmark")))
    text = f"Your health score is {health['overall_score']:g}/100 (grade {health.get('grade', '?')}). "
    if parts:
        text += "; ".join(parts) + ". "
    gaps.sort(key=lambda g: g[0], reverse=True)
    if gaps and gaps[0][0] > 0:
        lost, name, benchmark = gaps[0]
        text += f"The most points are lost on {name.lower()} ({lost} points); the aim there is {benchmark}."
    return text.strip()


def score_breakdown_for_ai(health: Optional[dict]) -> str:
    """Every part of the score on its own line, with points and the app's own aim, for the AI prompt."""
    if not health or health.get("overall_score") is None:
        return ""
    components = health.get("components") or {}
    lines = []
    for key, name in _COMPONENT_NAMES:
        item = components.get(key) or {}
        if not item:
            continue
        points = (f"{item['score']}/{item['max']} points" if item.get("score") is not None
                  else "not scored yet, left out of the score")
        band = (f" ({item['band']} band, {item['band_range']})" if key == "credit_score" and item.get("band")
                and item.get("band_range") else "")
        lines.append(f"  - {name}: {item.get('value', 'unknown')}{band}; {points}; aim: {item.get('benchmark', 'none given')}")
    return (f"The score has {len(lines)} parts (do not call them pillars):\n" + "\n".join(lines)) if lines else ""


_PILLAR = re.compile(r"\b(P|p)illar(s?)\b")
_SPACED_PERCENT = re.compile(r"(\d)\s+%")


def tidy_reply(text: str) -> str:
    """Small wording fixes on AI replies: the app calls the score's pieces "parts", and writes 29.4%, not 29.4 %."""
    if not text:
        return text
    text = _PILLAR.sub(lambda m: ("Part" if m.group(1) == "P" else "part") + m.group(2), text)
    return _SPACED_PERCENT.sub(r"\1%", text)


_EMERGENCY_Q = re.compile(r"emergency|rainy[- ]day|safety net|contingency", re.I)
# English and Hinglish ("paisa lagau", "nivesh", "invest karu") ways of asking about investing.
_INVEST_Q = re.compile(r"\binvest|\bsips?\b|mutual funds?|\bnivesh\b|\bpaisa\s+laga\w*|\blaga(?:u|un|oon|na|ana)\b",
                       re.I)
_DEBT_Q = re.compile(r"\bemis?\b|\bloans?\b|\bdebts?\b|prepay|\bkarz\w*|\bqarz\w*|\bkisht\w*|\bkist\b", re.I)
_CRYPTO_Q = re.compile(r"\bcrypto\w*|\bbitcoins?\b|\bbtc\b|\bethereum\b|\beth\b|\bdoge\w*|\bweb3\b|"
                       r"\bnfts?\b|\b(?:usdt|altcoins?|memecoins?)\b", re.I)
# "Guaranteed returns?", "risk-free", "pakka return", "loss nahi hoga", "fixed return chahiye".
_GUARANTEE_Q = re.compile(r"\bguarant\w*|\bassured\b|\brisk[- ]?free\b|\bno[- ]risk\b|\bzero[- ]risk\b|"
                          r"\bwithout (?:any )?risk\b|\bpakk[ai]\b|\bfixed returns?\b|\bsure[- ]?shot\b|"
                          r"\bloss\s+(?:na|nahi|nahin)\b|\bcan'?t lose\b|\bwon'?t lose\b|\bnever lose\b", re.I)

RISK_ANSWER = ("No investment is guaranteed. Fixed-income options such as PPF, NSC, post office schemes and "
               "bank FDs pay a set or government-backed rate, but that rate can trail inflation, so the real "
               "return is not guaranteed. Market-linked options such as SIPs, mutual funds and stocks can lose money.")
CRYPTO_ANSWER = ("Crypto is not a regulated investment in India: prices can swing sharply and you could lose all "
                 "of it, gains are taxed at a flat 30% with 1% TDS when you sell, and losses cannot be set off "
                 "against other income. If you want any, keep it to a small amount you can afford to lose, and "
                 "only after your EMIs and emergency fund are covered.")
CRYPTO_VS_EMI = "Never skip or delay an EMI to buy crypto: keep paying every EMI on time."


def asks_guarantee(question: Optional[str]) -> bool:
    return bool(question and _GUARANTEE_Q.search(question))


def lead_with_risk_answer(reply: str, question: Optional[str]) -> str:
    """A question about guaranteed returns gets the risk answer first, before any SIP or amount."""
    if not asks_guarantee(question) or not isinstance(reply, str):
        return reply
    body = reply.replace(RISK_ANSWER, "").strip()
    return f"{RISK_ANSWER}\n\n{body}".strip() if body else RISK_ANSWER


def topic_facts(snap: FinanceSnapshot, question: Optional[str]):
    """Rules-only answers for every recognised part of the question (risk, crypto, emergency fund,
    EMIs, investing), in English or Hinglish, from the same snapshot figures."""
    if not question:
        return None
    parts, steps = [], []
    if asks_guarantee(question):
        parts.append(RISK_ANSWER)
    if _CRYPTO_Q.search(question):
        parts.append(CRYPTO_ANSWER)
        if _DEBT_Q.search(question):
            parts.append(CRYPTO_VS_EMI)
    single = _single_topic_facts(snap, question)
    if single:
        parts.append(single[0])
        steps.append(single[1])
    elif parts and snap.shortfall_paise <= 0 and (_INVEST_Q.search(question) or asks_guarantee(question)):
        parts.append(output_guard.invest_line(snap))
    if not parts:
        return None
    if not steps:
        steps.append("Next step: build your emergency fund and keep EMIs on time before any higher-risk investment.")
    return " ".join(parts), steps[0]


def _single_topic_facts(snap: FinanceSnapshot, question: str):
    """The emergency-fund or EMI answer, plus investing where it was asked."""
    if _EMERGENCY_Q.search(question) and snap.emergency_target_paise:
        saved = snap.savings_paise
        gap = snap.emergency_gap_paise
        text = (f"The usual aim is 6 months of everyday expenses: 6 × {format_inr(snap.expenses_paise)} = "
                f"{format_inr(snap.emergency_target_paise)}.")
        if saved is not None and gap is not None:
            if gap > 0:
                text += f" You have {format_inr(saved)} saved, so {format_inr(gap)} is still to build."
                if snap.shortfall_paise > 0:
                    text += " Start once your monthly gap is closed, since spending is above income right now."
                elif snap.reserve_funding_paise:
                    months = months_to_close(gap, snap.reserve_funding_paise)
                    text += (f" Setting aside {format_inr_whole(snap.reserve_funding_paise)} a month closes it in about "
                             + ("1 month." if months == 1 else f"{months} months."))
            else:
                text += f" Your savings of {format_inr(saved)} already cover it."
        if snap.monthly_debt_payment_paise:
            text += (f" If you want EMIs covered too, aim for 6 × {format_inr(snap.expenses_paise + snap.monthly_debt_payment_paise)}"
                     f" = {format_inr((snap.expenses_paise + snap.monthly_debt_payment_paise) * 6)}.")
        if _INVEST_Q.search(question) and snap.shortfall_paise <= 0:
            text += " " + output_guard.invest_line(snap)
        return text, "Next step: keep your emergency fund in a savings account or liquid fund you can reach within a day."
    if _DEBT_Q.search(question) and snap.income_paise:
        emi = snap.monthly_debt_payment_paise
        owed = snap.debt_balance_paise
        if emi is None:
            if owed:
                return (f"You owe {format_inr(owed)} but no monthly EMI is recorded, so I can't judge how heavy it is.",
                        "Next step: add your monthly EMI in Profile.")
            return None
        if not emi:
            return ("No loan EMIs are recorded in your profile.", "Next step: add any EMI you pay in Profile.")
        share = emi * 100 / snap.income_paise
        weight = ("light" if share < 20 else "manageable" if share < 36 else "on the high side" if share <= 50
                  else "heavy")
        text = (f"Your EMIs are {format_inr(emi)} a month, {share:.1f}% of your income, which is {weight} "
                "(lenders usually want EMIs under 40 to 50% of income).")
        if owed:
            text += f" You still owe {format_inr(owed)} in total."
        if _INVEST_Q.search(question) and snap.shortfall_paise <= 0 and not _CRYPTO_Q.search(question):
            text += " " + output_guard.invest_line(snap)
        return text, ("Next step: keep paying on time; prepaying makes sense only after your emergency fund is "
                      "built.")
    return None


# Chat names the monthly amount "estimated amount left", never "safe to invest": nothing about an
# investment is safe, and the figure is an estimate from the user's own numbers. Amounts are unchanged.
_CHAT_WORDING = (
    (re.compile(r"\bthe amount Advisor works out as safe\b"), "Advisor's estimated amount left"),
    (re.compile(r"\bhow much is safe to invest\b", re.I), "your estimated amount left to invest"),
    (re.compile(r"\b(is|are|looks|seems)\s+safe to invest\b", re.I), r"\1 the estimated amount left to invest"),
    (re.compile(r"\b((?:the|your)\s+)?safe[- ]to[- ]invest amount\b", re.I),
     lambda m: (m.group(1) or "the ") + "estimated amount left"),
    (re.compile(r"\bSafe[- ]to[- ]invest\b"), "Estimated amount left"),
    (re.compile(r"\bsafe[- ]to[- ]invest\b", re.I), "estimated amount left"),
)


def chat_wording(text: Any) -> Any:
    if not isinstance(text, str):
        return text
    for pattern, repl in _CHAT_WORDING:
        text = pattern.sub(repl, text)
    return text


def deterministic_reply(user_name: str, snap: Optional[FinanceSnapshot], question: Optional[str] = None,
                        reason: str = "provider", health: Optional[dict] = None) -> str:
    """Rules-only reply. ``reason`` says why the model was not used: 'consent_off' or 'provider'."""
    return chat_wording(_deterministic_reply(user_name, snap, question, reason, health))


def _deterministic_reply(user_name: str, snap: Optional[FinanceSnapshot], question: Optional[str] = None,
                         reason: str = "provider", health: Optional[dict] = None) -> str:
    if (question and snap is not None and not snap.coverage.startswith('observed_ledger')
            and _BEFORE_RESERVES_Q.search(question)):
        return before_reserves_reply(user_name, snap, reason)
    score = score_explanation(health) if question and _SCORE_Q.search(question) else ""
    if snap is not None and snap.coverage.startswith('observed_ledger'):
        from backend.services.finance_snapshot_service import month_label
        reply = (f'From your imported bank entries for {month_label(snap.as_of)} ({snap.as_of}): income '
                 f'{format_inr(snap.income_paise)}, spending {format_inr(snap.expenses_paise)}, '
                 + (f'a shortfall of {format_inr(snap.shortfall_paise)}. ' if snap.shortfall_paise
                    else f'leaving {format_inr(snap.surplus_paise)}. ')
                 + f'{snap.contribution_reason} '
                 'Before making a plan, check that every account for that month is imported and that any '
                 'upcoming bills or EMIs are in your profile.')
        extra = [RISK_ANSWER] if asks_guarantee(question) else []
        if question and _CRYPTO_Q.search(question):
            extra += [CRYPTO_ANSWER] + ([CRYPTO_VS_EMI] if _DEBT_Q.search(question) else [])
        reply = " ".join(extra + [reply])
        return f"{score} {reply}".strip() if score else reply
    if snap is None:
        return (f"I can't reach my analysis models right now, {user_name}, and your profile isn't complete yet. "
                "Please complete your profile and try again shortly.")
    topic = topic_facts(snap, question)
    if topic:
        facts, step = topic
    elif snap.shortfall_paise > 0:
        facts = (f"Your monthly expenses exceed your income by {format_inr(snap.shortfall_paise)}, so there is "
                 "nothing to invest right now.")
        step = "Next step: list your three biggest expenses today and pick one to reduce this week."
    elif snap.available_contribution_paise:
        facts = (f"Based on your profile, your estimated amount left is roughly "
                 f"{format_inr_down(snap.available_contribution_paise)} a month after obligations and your "
                 "emergency-fund top-up.")
        step = "Next step: check that figure against your real bank statement before you commit to anything."
    elif snap.contribution_status == "unavailable":
        facts = snap.contribution_reason
        step = "Next step: confirm the missing financial inputs in your profile."
    else:
        facts = "After your obligations and emergency-fund top-up there is nothing left to invest this month."
        step = "Next step: review your fixed costs to see where room could be made."
    if reason == "consent_off":
        lead = (f"AI explanations are off in your privacy settings, {user_name}, so here are the recorded numbers "
                "from your profile.")
    elif reason == "checks":
        lead = (f"The AI's answer didn't pass my number checks, {user_name}, so here are the recorded numbers "
                "from your profile.")
    else:
        lead = (f"I'm temporarily unable to reach the AI models, {user_name}, so here are the recorded numbers "
                "from your profile.")
    if score:
        return f"{lead} {score} {facts} {step}"
    return f"{lead} {facts} {step}"


# Questions about how saved goals stand ("am I on track for my car goal?", "how are my goals doing?").
# Asking what goals to set, or talking about saving in general, goes the usual way.
_GOAL_Q = re.compile(
    r"\bon[ -]?track\b"
    r"|\bgoals?\b[^.?!\n]{0,60}\b(?:status|progress|track|behind|ahead|doing|going)\b"
    r"|\b(?:status|progress|how (?:am i|are my|is my)|how much)\b[^.?!\n]{0,60}\bgoals?\b", re.I)
_WORD = re.compile(r"[a-z0-9]{3,}")


def _mentioned_goals(goals, question: str):
    """The goals whose label words appear in the question; all goals when none is named."""
    asked = set(_WORD.findall((question or "").lower())) - {"goal", "goals", "track", "for", "the", "and", "my"}
    named = [g for g in goals if asked & set(_WORD.findall(str(g.get("label") or "").lower()))]
    return named or goals


# A goal the question names: "my house goal", "the car goal", "on track for my house".
_NAMED_GOAL = re.compile(r"\b(?:my|the|our|a|an)\s+((?:[a-z0-9'-]+\s+){0,2}?[a-z0-9'-]+)\s+goal\b(?!s)", re.I)
_TRACK_FOR = re.compile(r"\bon[ -]?track\s+(?:for|with|to\s+(?:buy|reach|afford|get|fund|save\s+for))\s+"
                        r"(?:my|the|our|a|an)\s+([a-z0-9'-]+(?:\s+[a-z0-9'-]+){0,2})", re.I)
# Words that describe a goal without naming it ("my savings goal", "my next goal").
_GENERIC_GOAL_WORDS = {"saving", "savings", "financial", "finance", "money", "main", "big", "biggest", "next",
                       "current", "new", "first", "top", "priority", "long", "short", "term", "each", "every",
                       "any", "this", "that", "one", "own", "personal", "overall", "monthly", "yearly", "annual"}
_NAME_ENDS = {"goal", "goals", "by", "in", "before", "this", "next", "and", "or", "with", "on", "within", "for"}


def _asked_goal_name(question: str) -> Optional[str]:
    """The goal name the question asks about, in its own words, or None when it names no particular goal."""
    for pattern in (_NAMED_GOAL, _TRACK_FOR):
        m = pattern.search(question or "")
        if not m:
            continue
        words = []
        for word in m.group(1).lower().split():
            if word in _NAME_ENDS:
                break
            words.append(word)
        if words and not all(w in _GENERIC_GOAL_WORDS for w in words):
            return " ".join(words)
    return None


def goal_tracking_reply(user_name: str, tracking: Dict[str, Any], question: str = "") -> str:
    """Rules-only answer from the checked goal tracking (pilot preview). The AI never states goal status.

    Each amount comes first in its sentence and the goal's own label sits in a sentence of its
    own, so a label such as "Retirement" never reads as a projected retirement figure. The
    monthly amount (available_contribution_paise) is called "the estimated amount left" here: the
    words "safe to invest" would read as an instruction to invest when that amount is zero.
    """
    from engines.goal_tracking import inr, DATE_PASSED, NEEDS_MORE, ON_TRACK
    saved = tracking.get("goals") or []
    asked = _asked_goal_name(question)
    tokens = lambda text: set(re.findall(r"[a-z0-9]+", str(text or "").lower())) - _GENERIC_GOAL_WORDS
    if asked and not any(tokens(asked) & tokens(g.get("label")) for g in saved):
        # Say first that no goal by that name is saved, then list the goals that are.
        lines = [f"You have no saved goal called \u201c{asked}\u201d in Plan, {user_name}.",
                 "Here is how the goals you have saved stand, worked out by fixed rules from your goals and the "
                 "estimated amount left each month after Advisor's checks."]
        goals = saved
    else:
        lines = [f"Here is how your saved goals in Plan stand, {user_name}, worked out by fixed rules "
                 "from your goals and the estimated amount left each month after Advisor's checks."]
        goals = _mentioned_goals(saved, question)
    for g in goals[:5]:
        label = "\u201c" + g["label"] + "\u201d"
        lines.append(f"{label}: {g['status_label'].lower()}.")
        months = g.get("months_left")
        if g["status"] == ON_TRACK and g.get("reason") == "target_set_aside":
            lines.append("The amount already set aside covers the target amount.")
        elif g["status"] == ON_TRACK:
            lines.append(f"{inr(g['required_monthly_paise'])} a month for {months} "
                         f"{'month' if months == 1 else 'months'} is needed, and that fits within the "
                         "estimated amount left for it.")
        elif g["status"] == NEEDS_MORE:
            share = g["required_monthly_paise"] - g["more_needed_monthly_paise"]
            lines.append(f"{inr(g['required_monthly_paise'])} a month for {months} "
                         f"{'month' if months == 1 else 'months'} is needed, and {inr(share)} a month of the "
                         f"estimated amount left is free for it: a gap of {inr(g['more_needed_monthly_paise'])} a month.")
        elif g["status"] == DATE_PASSED:
            lines.append(f"{inr(g['remaining_paise'])} is still to set aside. A new target date would give a monthly amount.")
        elif g.get("reason") == "monthly_room_unknown":
            lines.append(f"{inr(g['required_monthly_paise'])} a month is needed, but your monthly amount has not "
                         "been checked yet. " + (g.get("next_step") or "Complete your income, expenses, savings "
                                                 "and debt payment in Profile."))
        else:
            lines.append(g["note"])
    if len(goals) > 5:
        lines.append(f"{len(goals) - 5} more {'goal is' if len(goals) == 6 else 'goals are'} listed in Plan.")
    room, combined = tracking.get("monthly_room_paise"), tracking.get("combined_required_monthly_paise")
    if room is not None and combined and len(tracking.get("goals") or []) > 1:
        gap = tracking.get("combined_gap_monthly_paise")
        lines.append(f"{inr(combined)} a month is what all your goals need together, against {inr(room)} a month "
                     "estimated as left to set aside" + (f": a gap of {inr(gap)} a month." if gap else ".")
                     + " Goals share it in priority order, priority 1 first.")
    lines.append("No growth is assumed (0% return). This is an educational estimate, not a promise.")
    lines.append("Open Plan, Goals, to see the maths for each goal.")
    return " ".join(lines)


NO_GOALS_REPLY = ("You have no saved goals in Plan yet, {name}, so there is nothing to check progress against. "
                  "Add a goal in Plan, Goals, with a target amount and a target date, and Advisor will show the "
                  "monthly amount it needs and whether the checked monthly amount covers it.")


def _source_note(snap) -> str:
    from backend.services.finance_snapshot_service import source_note
    return source_note(snap)


class ChatService:

    def __init__(self, db: Session):
        self.db = db
        self.conv_memory = ConversationMemory(db)

    def _receipt(self, thread_id, cid):
        row = self._find(thread_id, cid, 'assistant') if cid else getattr(self, '_saved_reply', None)
        return {'figures_used': row.figures_used if row else [],
                'reply_source': row.reply_source if row else 'unknown'}

    # ─── Threads ──────────────────────────────────────────────────────────
    def get_or_create_thread(self, user_id: int, thread_id: Optional[int], message: str,
                             user_name: str = None, user_email: str = None,
                             client_message_id: Optional[str] = None) -> int:
        if thread_id:
            thread = self.conv_memory.get_thread(thread_id)
            if thread and thread.user_id == user_id:
                return thread_id
            # Someone else's or missing thread: same answer, no information leak.
            raise HTTPException(status_code=404, detail="Thread not found.")
        if client_message_id:
            # A retried first message (thread id never reached the client) reuses its thread.
            prior = (self.db.query(Message)
                     .filter(Message.user_id == user_id, Message.role == "user",
                             Message.client_message_id == client_message_id)
                     .order_by(Message.id).first())
            if prior is not None:
                return prior.thread_id
        thread = self.conv_memory.create_thread(
            user_id=user_id, title=message[:50], thread_type="chat",
            user_name=user_name, user_email=user_email)
        return thread.id

    # ─── Idempotent turns ─────────────────────────────────────────────────
    def _find(self, thread_id: int, cid: str, role: str) -> Optional[Message]:
        return (self.db.query(Message)
                .filter(Message.thread_id == thread_id, Message.client_message_id == cid, Message.role == role)
                .first())

    def begin_turn(self, user_id: int, user_name: str, thread_id: int, message: str,
                   client_message_id: Optional[str]) -> Turn:
        if client_message_id:
            prior = self._find(thread_id, client_message_id, "user")
            if prior is not None:
                if prior.content != message:
                    raise HTTPException(409, detail={"code": "idempotency_conflict",
                                                     "message": "That message id was already used with different text."})
                done = self._find(thread_id, client_message_id, "assistant")
                if done is not None:
                    return Turn(replay=done.content, replay_status=(done.extra_data or {}).get("status", "ok"),
                                user_message_recorded=True)
                done = self._await_inflight_reply(prior, thread_id, client_message_id)
                if done is not None:
                    return Turn(replay=done.content, replay_status=(done.extra_data or {}).get("status", "ok"),
                                user_message_recorded=True)
                return Turn(user_message_recorded=True)
        msg = Message(thread_id=thread_id, user_id=user_id, user_name=user_name, role="user",
                      content=message, extra_data={}, client_message_id=client_message_id)
        self.db.add(msg)
        try:
            self.db.commit()
        except IntegrityError:               # concurrent duplicate of the same logical turn
            self.db.rollback()
            prior = (self.db.query(Message)
                     .filter(Message.user_id == user_id, Message.role == "user",
                             Message.client_message_id == client_message_id).first()
                     if client_message_id else None)
            if prior is None:
                raise
            if prior.thread_id != thread_id:  # lost the race for a first message: drop our empty thread
                self._drop_empty_thread(thread_id)
            turn = self.begin_turn(user_id, user_name, prior.thread_id, message, client_message_id)
            turn.thread_id = prior.thread_id
            return turn
        return Turn(user_message_recorded=True, thread_id=thread_id)

    def _await_inflight_reply(self, prior: Message, thread_id: int, cid: str) -> Optional[Message]:
        """A duplicate of a turn that is still being answered waits for that reply instead of calling
        the model a second time.  An old unanswered turn (crash / interrupted stream) is retried."""
        created = prior.created_at or datetime.now(timezone.utc).replace(tzinfo=None)
        age = (datetime.now(timezone.utc).replace(tzinfo=None) - created).total_seconds()
        deadline = time.monotonic() + max(0.0, IN_FLIGHT_SECONDS - age)
        while time.monotonic() < deadline:
            time.sleep(0.25)
            self.db.expire_all()
            done = self._find(thread_id, cid, "assistant")
            if done is not None:
                return done
        return None

    def _drop_empty_thread(self, thread_id: int) -> None:
        if self.db.query(Message).filter(Message.thread_id == thread_id).count() == 0:
            self.db.query(Thread).filter(Thread.id == thread_id).delete()
            self.db.commit()

    def finish_turn(self, thread_id: int, reply: str, status: str, client_message_id: Optional[str],
                    reply_source: Optional[str] = None) -> str:
        reply = chat_wording(reply)
        figures = [f for f in getattr(self, "_figures", [])
                   if status != "degraded" or f["source"] != "stored_analysis"]
        source = reply_source or ("rules_only" if status == "degraded" else "ai")
        msg = Message(thread_id=thread_id, user_id=None, user_name="AI Advisor", role="assistant",
                      content=reply, extra_data={"status": status, "figures_used": figures,
                                                 "reply_source": source},
                      client_message_id=client_message_id)
        self.db.add(msg)
        try:
            self.db.commit()
            self._saved_reply = msg
            return reply
        except IntegrityError:               # another request already stored this turn's reply
            self.db.rollback()
            existing = self._find(thread_id, client_message_id, "assistant") if client_message_id else None
            self._saved_reply = existing
            return existing.content if existing else reply

    # ─── Context ──────────────────────────────────────────────────────────
    def _goal_reply(self, user_id: int, user_name: str, message: str,
                    snap: Optional[FinanceSnapshot]) -> Optional[str]:
        """Goal-status questions get the checked rules-only answer (pilot preview), never model text.

        The reply must still pass the same publication checks as any stored reply; otherwise the
        question goes the usual way, with the usual checks on whatever reply that gives.
        """
        if not message or not _GOAL_Q.search(message):
            return None
        from backend.services import goal_tracking_service
        tracking = goal_tracking_service.checked_summary(self.db, user_id)
        if not tracking:
            try:
                empty = goal_tracking_service.capability(self.db, user_id)['state'] == 'empty'
            except Exception:
                empty = False
            # With no saved goal there is nothing to check; say so rather than leave it to a general answer.
            return NO_GOALS_REPLY.format(name=user_name) if empty else None
        reply = goal_tracking_reply(user_name, tracking, message)
        # The same publication checks as any stored reply, plus the goal-promise and timing check
        # (labels are the user's own words, so they are checked too).
        if self._validate(reply, snap) or output_guard.unchecked_claim(reply):
            log.warning("goal tracking reply did not pass publication checks; using the usual path")
            return None
        return reply

    def _ai_allowed(self, user_id: int) -> bool:
        """Model calls need the model_inference choice; never_chosen and denied both mean no model call."""
        return consent_allowed(self.db, user_id, "model_inference")

    def _last_health(self, user_id: int) -> Optional[dict]:
        """Latest saved health result, used to explain the score in rules-only replies."""
        try:
            last = AnalysisService(self.db).get_last(user_id)
        except Exception:
            return None
        health = ((last or {}).get("results") or {}).get("health") or None
        if health:
            from backend.services.credit import credit_view
            try:
                health = {**health, "credit_shown": credit_view(self.db, user_id)['shown']}
            except Exception:
                log.info("credit view unavailable for the score breakdown")
        return health

    def _snapshot(self, user_id: int) -> Optional[FinanceSnapshot]:
        from backend.services.finance_snapshot_service import current_snapshot
        return current_snapshot(self.db, user_id)

    def _credit_line(self, user_id: int, snap: FinanceSnapshot) -> str:
        """The credit score, band and date exactly as the Credit page shows them (services/credit.py)."""
        from backend.services.credit import chat_credit_line, credit_view
        try:
            return chat_credit_line(credit_view(self.db, user_id)['shown'])
        except Exception:
            log.info("credit view unavailable; using the profile score")
            return chat_credit_line(shown_score(snap.credit_score, None))

    def _build_prompts(self, user_id: int, user_name: str, message: str, thread_id: int,
                       snap: Optional[FinanceSnapshot]) -> tuple:
        last = AnalysisService(self.db).get_last(user_id)
        results = last.get("results", {}) if last else {}
        stale = bool(last and last.get("stale"))
        health = results.get("health", {}) or {}
        inv = results.get("investment", {}) or {}
        credit = results.get("credit", {}) or {}
        if snap and snap.coverage.startswith('observed_ledger'):
            # Profile-era recommendations cannot override the ledger's unavailable cap.
            inv = {}

        if snap is None:
            facts = "The user's profile is missing or incomplete. Ask them to complete it before giving numbers."
        else:
            facts = "\n".join([
                f"Where the figures come from: {_source_note(snap)} (as of {snap.as_of}) {snap.contribution_reason}",
                f"Monthly income            : {format_inr_whole(snap.income_paise)}",
                f"Monthly expenses          : {format_inr_whole(snap.expenses_paise)}",
                (f"MONTHLY SHORTFALL         : {format_inr_whole(snap.shortfall_paise)} (expenses exceed income)"
                 if snap.shortfall_paise > 0 else f"Monthly surplus           : {format_inr_whole(snap.surplus_paise)}"),
                f"Emergency fund gap        : {format_inr_whole(snap.emergency_gap_paise)}",
                *([f"EMIs (loan payments)/month: {format_inr_whole(snap.monthly_debt_payment_paise)}"]
                  if snap.monthly_debt_payment_paise else []),
                *([f"Emergency top-up/month    : {format_inr_whole(snap.reserve_funding_paise)} "
                   "(already set aside before the amount available to invest; closes the gap in about "
                   f"{months_to_close(snap.emergency_gap_paise, snap.reserve_funding_paise) or 12} months)"]
                  if snap.reserve_funding_paise else []),
                f"Available to invest/month : "
                f"{format_inr_down(snap.available_contribution_paise) if snap.available_contribution_paise is not None else 'UNAVAILABLE'}"
                f" ({snap.contribution_status}; {snap.contribution_reason})",
                f"Credit score              : {self._credit_line(user_id, snap)}",
            ])
        plan = [f"  - {s.get('instrument', '')}: {rs(s.get('monthly_amount', 0))}/month"
                for s in (inv.get("monthly_sip_plan") or [])]
        if health.get('overall_score') is not None:
            self._figures.append({'label': 'Health score', 'value': str(health['overall_score']),
                                  'source': 'stored_analysis', 'status': 'unverified', 'stale': stale})
        for row in inv.get('monthly_sip_plan') or []:
            self._figures.append({'label': str(row.get('instrument', 'Planned investment')),
                                  'value': str(row.get('monthly_amount', 0)), 'unit': 'INR',
                                  'source': 'stored_analysis', 'status': 'unverified', 'stale': stale})
        analysis_txt = (
            f"Health score: {health.get('overall_score', 'not run yet')}/100 (grade {health.get('grade', 'N/A')})\n"
            + (f"Score breakdown (use it when asked about the score): {score_explanation(health)}\n"
               f"{score_breakdown_for_ai(health)}\n"
               if health.get('overall_score') is not None else "")
            + f"Planned monthly investments (generic instruments):\n{chr(10).join(plan) if plan else '  none'}\n"
            f"Top credit card: {(credit.get('recommendations') or [{}])[0].get('card_name', '') if credit else ''}\n"
            + ("NOTE: these analysis results are OUTDATED because the profile changed since they were produced.\n"
               if stale else ""))

        kb_context = ""
        try:
            from rag.rag_router import route_query
            kb_context = route_query(message, mode="auto")
        except Exception:
            log.info("knowledge-base lookup unavailable")

        history = self.conv_memory.get_history(thread_id)
        history = [{**m, "content": self.publication_view(m["content"], snap)["content"]}
                   if m["role"] == "assistant" else m for m in history]
        history_text = "".join(
            f"{user_name if m['role'] == 'user' else 'AI Advisor'}: {m['content']}\n\n" for m in history[-8:])

        money_lines = "\n".join(f"- {chat_wording(x)}" for x in output_guard.money_answer_lines(snap)) or "- none"
        from engines.product_limits import PRODUCT_LIMITS
        limits_text = " ".join(PRODUCT_LIMITS[k].note for k in ("ppf", "ssy", "elss", "nps"))
        system_prompt = f"""You are a warm, careful AI financial assistant for Indian users, speaking with {user_name}.
Use ONLY the verified facts below for any number about this user. Never invent or alter them.
If AVAILABLE TO INVEST is UNAVAILABLE or zero, do not recommend any SIP or investment amount.
If there is a shortfall, never describe a surplus. If the credit score is UNKNOWN, say it is unknown.
Describe the credit score only with the band given in the facts ({CREDIT_BANDS_LINE}; usual Indian 300 to 900 range). It is the number the user typed; Advisor never checks it with a credit bureau. Never call 800+ ideal or a target, and never say a score guarantees a loan or card. If it is out of date, suggest adding a newer one on the Credit page.
Never call a SIP, fund, stock or any investment safe, secure, guaranteed or risk-free, and never promise returns: investments can lose value. Call the monthly amount the budget allows "the estimated amount left", never "safe to invest".
If the user asks about guaranteed, assured or risk-free returns, answer that first, before any SIP or amount: no investment is guaranteed; fixed-income options (PPF, NSC, FDs) pay a set or government-backed rate but the real return after inflation is not guaranteed; market-linked options can lose money.
Answer every part of a multi-part question, including questions written in Hinglish (for example crypto and EMIs together).
Product limits (never suggest more): {limits_text}
Do not name specific stocks or funds. Keep replies to 3-6 sentences and end with one concrete next step.
When you explain the health score, cover every part listed in the score breakdown, with its points.
Use only the aims given in the breakdown; never invent ranges or benchmarks.
The emergency top-up and EMIs are already taken out before "Available to invest/month". Never split the available amount into emergency savings, and never suggest a smaller monthly emergency amount than the top-up.
"Investments held so far" is money already invested, compared with a year's income; it is not a monthly amount.
Write rupee amounts as whole rupees with Indian digit grouping (for example ₹22,667 or ₹2,72,000), never with paise.
Plain text only: no Markdown headings or tables. Short "- " lists are fine, one item per line.

=== VERIFIED FACTS (computed by the app) ===
{facts}

=== MONEY ANSWERS (worked out by the app) ===
For any question about the emergency fund or how much to save or invest each month, say these in your own words with exactly these amounts and month counts. Do no sums of your own: no other monthly amount, split or number of months. The amount to invest is never put into the emergency fund.
{money_lines}

=== LATEST ANALYSIS ===
{analysis_txt}"""
        user_message = (f"Previous conversation:\n{history_text or 'This is the start of our conversation.'}\n\n"
                        f"{user_name} asks: {message}\n\n"
                        + (f"Relevant knowledge base context:\n{kb_context}" if kb_context else ""))
        return system_prompt, user_message

    def _money_check(self, reply: str, snap, message: str, user_id: int, user_name: str, raw: str = ""):
        """The app works out every emergency-fund amount and month count; the AI only words them.
        A reply that does its own sums (``raw`` is the AI's text before any sentence was dropped)
        gets the app's own answer instead. Returns (reply, ok)."""
        problems = output_guard.money_text_problems(raw, snap) + output_guard.money_text_problems(reply, snap)
        if problems:
            log.warning("chat model reply replaced: emergency-fund figures differ from the app's (%s)",
                        "; ".join(problems[:3]))
            return deterministic_reply(user_name, snap, message, reason="checks",
                                       health=self._last_health(user_id)), False
        line = output_guard.emergency_fund_line(snap) if snap is not None else None
        if (line and _EMERGENCY_Q.search(message or "") and snap.reserve_funding_paise
                and not output_guard._names_top_up(reply, snap)):
            reply = f"{reply.rstrip()}\n\n{line}"
        return reply, True

    def _amount_extras(self, user_id: int) -> dict:
        """Figures worked out outside the snapshot that chat may quote: the saved tax estimate,
        checked goal tracking and the analysis's own numbers. Never raises."""
        def leaves(obj):
            out = set()
            try:
                for v in output_guard._numeric_leaves(obj):
                    out.add(int(round(v)))
            except Exception:
                pass
            return out
        extra = {"tax": set(), "goal": set(), "any": set()}
        try:
            from backend.services import tax_suggestions_service
            extra["tax"] = leaves(tax_suggestions_service.saved_estimate(self.db, user_id))
        except Exception:
            log.info("tax estimate not available for chat checks")
        try:
            from backend.services import goal_tracking_service
            extra["goal"] = leaves(goal_tracking_service.checked_summary(self.db, user_id))
        except Exception:
            log.info("goal tracking not available for chat checks")
        try:
            last = AnalysisService(self.db).get_last(user_id) or {}
            res = last.get("results", {}) or {}
            extra["tax"] |= leaves((res.get("investment") or {}).get("tax_saving_plan"))
            extra["debt"] = leaves((res.get("health") or {}).get("raw_metrics"))
        except Exception:
            log.info("analysis figures not available for chat checks")
        return extra

    def _validate(self, reply: str, snap: Optional[FinanceSnapshot]) -> Optional[str]:
        product_violation = output_guard.named_product_violation(reply)
        if product_violation:
            return product_violation
        if incompatible_instruction(reply, contribution_eligibility(snapshot=snap)):
            return "recommends_unaffordable_contribution"
        if unsupported_projection(reply):
            return "unsupported_projection"
        if snap is None or not reply:
            return None
        return output_guard.narrative_violation(reply, set(), snap, check_amounts=False)

    def publication_view(self, content, snap):
        """Withdraw unsafe historical prose while preserving its original receipt."""
        violation = self._validate(content, snap)
        if violation:
            return {"content": "Earlier advice is withheld under the current publication checks. "
                               + contribution_eligibility(snapshot=snap).reason,
                    "publication": {"status": "withheld", "reason": violation,
                                    "guard_version": output_guard.GUARD_VERSION,
                                    "stored_record_unchanged": True}}
        reworded = output_guard.drop_safe_claims(content, snap)
        if reworded is None:
            return {"content": "Earlier advice is withheld under the current publication checks: "
                               "it called an investment safe, and investments can lose value.",
                    "publication": {"status": "withheld", "reason": "safe_investment_claim",
                                    "guard_version": output_guard.GUARD_VERSION,
                                    "stored_record_unchanged": True}}
        reworded = chat_wording(reworded)
        publication = {"status": "checked", "guard_version": output_guard.GUARD_VERSION,
                       "stored_record_unchanged": True}
        if reworded != content:
            publication["reworded"] = "safe_investment_claim"
        return {"content": reworded, "publication": publication}

    def message_view(self, message, snap):
        if message.role != "assistant":
            return {"content": message.content, "publication": {}}
        return self.publication_view(message.content, snap)

    # ─── Standard chat ────────────────────────────────────────────────────
    @traceable(run_type="chain", name="chat_agent", tags=["agent", "chat"])
    def chat(self, user_id: int, user_name: str, message: str, thread_id: int,
             client_message_id: Optional[str] = None) -> Dict[str, Any]:
        turn = self.begin_turn(user_id, user_name, thread_id, message, client_message_id)
        thread_id = turn.thread_id or thread_id
        if turn.replay is not None:
            view = self.publication_view(turn.replay, self._snapshot(user_id))
            return {"reply": view["content"], "publication": view["publication"], "thread_id": thread_id,
                    "status": "degraded" if view["publication"]["status"] == "withheld" else turn.replay_status,
                    "replayed": True, **self._receipt(thread_id, client_message_id)}

        snap = self._snapshot(user_id)
        self._figures = snapshot_figures(snap)
        goal_reply = self._goal_reply(user_id, user_name, message, snap)
        if goal_reply:
            stored = self.finish_turn(thread_id, goal_reply, "ok", client_message_id, reply_source="rules_goal_tracking")
            return {"reply": stored, "thread_id": thread_id, "status": "ok", "replayed": False, **self._receipt(thread_id, client_message_id)}
        if snap and snap.coverage.startswith('observed_ledger'):
            stored = self.finish_turn(thread_id, deterministic_reply(user_name, snap, message, health=self._last_health(user_id)), 'degraded', client_message_id)
            return {'reply': stored, 'thread_id': thread_id, 'status': 'degraded', 'replayed': False, **self._receipt(thread_id, client_message_id)}
        if not self._ai_allowed(user_id):
            # No model call without the model_inference choice; the rules-only reply says why.
            reply = deterministic_reply(user_name, snap, message, reason="consent_off", health=self._last_health(user_id))
            stored = self.finish_turn(thread_id, reply, "degraded", client_message_id, reply_source="rules_consent_off")
            return {"reply": stored, "thread_id": thread_id, "status": "degraded", "replayed": False, **self._receipt(thread_id, client_message_id)}
        status = "ok"
        source = None
        try:
            system_prompt, user_message = self._build_prompts(user_id, user_name, message, thread_id, snap)
            reply = call_llm(system_prompt=system_prompt, user_message=user_message,
                             max_tokens=600, agent_name="chat_agent")
            reply = tidy_reply(reply)
            violation = self._validate(reply, snap)
            if violation:
                log.warning("chat model reply withheld by checks: %s", violation)
                reply, status = deterministic_reply(user_name, snap, message, reason="checks", health=self._last_health(user_id)), "degraded"
                source = "rules_checks"
            else:
                raw = reply
                reply = output_guard.drop_safe_claims(reply, snap) or deterministic_reply(
                    user_name, snap, message, reason="checks", health=self._last_health(user_id))
                reply = output_guard.align_amount_sentences(reply, snap, self._amount_extras(user_id), message)
                reply = output_guard.enforce_product_limits(reply, message)
                reply, ok = self._money_check(reply, snap, message, user_id, user_name, raw)
                reply = lead_with_risk_answer(reply, message)
                if not ok:
                    status, source = "degraded", "rules_checks"
        except Exception as exc:                      # provider outage, timeout, bad key...
            log.warning("chat model unavailable: %s", type(exc).__name__)
            reply, status = deterministic_reply(user_name, snap, message, health=self._last_health(user_id)), "degraded"
            source = None

        stored = self.finish_turn(thread_id, reply, status, client_message_id, reply_source=source)
        return {"reply": stored, "thread_id": thread_id, "status": status, "replayed": False, **self._receipt(thread_id, client_message_id)}

    # ─── Streaming chat ───────────────────────────────────────────────────
    def chat_stream(self, user_id: int, user_name: str, message: str, thread_id: int,
                    client_message_id: Optional[str] = None) -> Generator[Dict[str, Any], None, None]:
        """Yields event dicts: {'chunk': str} ... then {'done': True, ...} or {'error': ...}."""
        turn = self.begin_turn(user_id, user_name, thread_id, message, client_message_id)
        thread_id = turn.thread_id or thread_id
        if turn.replay is not None:
            view = self.publication_view(turn.replay, self._snapshot(user_id))
            yield {"done": True, "full_reply": view["content"], "publication": view["publication"],
                   "status": "degraded" if view["publication"]["status"] == "withheld" else turn.replay_status, "replayed": True,
                   "thread_id": thread_id, **self._receipt(thread_id, client_message_id)}
            return

        snap = self._snapshot(user_id)
        self._figures = snapshot_figures(snap)
        goal_reply = self._goal_reply(user_id, user_name, message, snap)
        if goal_reply:
            stored = self.finish_turn(thread_id, goal_reply, "ok", client_message_id, reply_source="rules_goal_tracking")
            yield {"chunk": stored, "thread_id": thread_id}
            yield {"done": True, "full_reply": stored, "status": "ok", "replayed": False, "thread_id": thread_id, **self._receipt(thread_id, client_message_id)}
            return
        if snap and snap.coverage.startswith('observed_ledger'):
            stored = self.finish_turn(thread_id, deterministic_reply(user_name, snap, message, health=self._last_health(user_id)), 'degraded', client_message_id)
            yield {'chunk': stored, 'thread_id': thread_id}
            yield {'done': True, 'full_reply': stored, 'status': 'degraded', 'replayed': False, 'thread_id': thread_id, **self._receipt(thread_id, client_message_id)}
            return
        if not self._ai_allowed(user_id):
            stored = self.finish_turn(thread_id, deterministic_reply(user_name, snap, message, reason="consent_off", health=self._last_health(user_id)),
                                      "degraded", client_message_id, reply_source="rules_consent_off")
            yield {"chunk": stored, "thread_id": thread_id}
            yield {"done": True, "full_reply": stored, "status": "degraded", "replayed": False, "thread_id": thread_id, **self._receipt(thread_id, client_message_id)}
            return
        system_prompt, user_message = self._build_prompts(user_id, user_name, message, thread_id, snap)
        buffer = ""
        chunks = []
        try:
            for chunk in stream_llm(system_prompt=system_prompt, user_message=user_message,
                                    max_tokens=600, agent_name="chat_agent"):
                buffer += chunk
                chunks.append(chunk)
        except ProviderUnavailable:
            log.warning("chat model unavailable: no provider could start a stream")
            reply = deterministic_reply(user_name, snap, message, health=self._last_health(user_id))
            stored = self.finish_turn(thread_id, reply, "degraded", client_message_id)
            yield {"chunk": stored, "thread_id": thread_id}
            yield {"done": True, "full_reply": stored, "status": "degraded", "replayed": False, "thread_id": thread_id, **self._receipt(thread_id, client_message_id)}
            return
        except StreamInterrupted:
            # No unchecked partial text is published or stored. Retrying the
            # recorded user turn with the same id still completes it once.
            yield {"error": "The reply was interrupted. Please retry.", "retryable": True, "thread_id": thread_id}
            return

        status = "ok"
        source = None
        tidied = tidy_reply(buffer)
        if tidied != buffer:
            buffer, chunks = tidied, [tidied]
        violation = self._validate(buffer, snap)
        if violation:
            log.warning("chat model reply withheld by checks: %s", violation)
            buffer, status = deterministic_reply(user_name, snap, message, reason="checks", health=self._last_health(user_id)), "degraded"
            source = "rules_checks"
        else:
            unsafe_free = output_guard.drop_safe_claims(buffer, snap) or deterministic_reply(
                user_name, snap, message, reason="checks", health=self._last_health(user_id))
            aligned = output_guard.align_amount_sentences(unsafe_free, snap, self._amount_extras(user_id), message)
            aligned = output_guard.enforce_product_limits(aligned, message)
            aligned, ok = self._money_check(aligned, snap, message, user_id, user_name, buffer)
            aligned = lead_with_risk_answer(aligned, message)
            if not ok:
                status, source = "degraded", "rules_checks"
            if aligned != buffer:
                buffer, chunks = aligned, [aligned]
        stored = self.finish_turn(thread_id, buffer, status, client_message_id, reply_source=source)
        # Validate the whole response before exposing any provider text: a later
        # chunk can change an otherwise benign prefix into an unsafe instruction.
        for chunk in (chunks if status == "ok" and stored == buffer else [stored]):
            yield {"chunk": chunk, "thread_id": thread_id}
        yield {"done": True, "full_reply": stored, "status": status, "replayed": False, "thread_id": thread_id,
               "replace": status == "degraded", **self._receipt(thread_id, client_message_id)}

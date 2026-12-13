"""Live check, 13 Dec: the AI summary made claims the rules never check.

- "you'll soon have a robust emergency cushion" (the gap takes about a year at this surplus)
- "steadily moving toward your car purchase and retirement plans" (goal progress is unchecked)
- "742 is below the ideal 800+" (in India 750+ is good; 800+ only earns full points here)
"""
from backend.services.output_guard import drop_goal_promise_sentences
from agents import summary_agent
import inspect

LIVE_MESSAGE = ("Keep up the disciplined savings and you’ll soon have a robust emergency cushion "
                "while steadily moving toward your car purchase and retirement plans.")
LIVE_SUMMARY = ("You have a solid savings rate of 29.4% of your ₹85,000 monthly income, but your "
                "emergency fund is only 0.8 months of expenses. Your credit score of 742 is below "
                "the ideal 800+ but still acceptable.")


def test_live_closing_line_is_dropped():
    assert drop_goal_promise_sentences(LIVE_MESSAGE) is None


def test_ideal_800_sentence_dropped_rest_kept():
    out = drop_goal_promise_sentences(LIVE_SUMMARY)
    assert "800" not in out
    assert out.startswith("You have a solid savings rate of 29.4%")
    assert "0.8 months of expenses." in out


def test_timing_words_dropped():
    for text in ("You will build the cushion quickly.", "In a few months your fund will be full.",
                 "Before long you can start investing.", "You'll have it shortly."):
        assert drop_goal_promise_sentences(text) is None, text


def test_progress_phrases_dropped():
    for text in ("You are on your way to retirement.", "You're getting closer to your goals.",
                 "You are steadily building wealth.", "Keep moving towards your home."):
        assert drop_goal_promise_sentences(text) is None, text


def test_plain_advice_kept():
    for text in ("Start as soon as you can by setting up an automatic transfer.",
                 "Build your emergency fund first, then invest the safe amount each month.",
                 "Your credit score of 742 is just under 750, which lenders in India treat as good.",
                 "Your goals are a car and retirement."):
        assert drop_goal_promise_sentences(text) == text, text


def test_prompt_forbids_the_three_claims():
    src = inspect.getsource(summary_agent)
    assert "how soon or how fast" in src
    assert "progress toward goals is not checked" in src
    assert "Do not call 800+ the ideal" in src


# ── Investing amount must match the safe-to-invest amount (live check, 13 Dec 18:52 UTC) ──

from types import SimpleNamespace as _NS

from backend.services.output_guard import _wrong_invest_amount, drop_wrong_invest_amount_sentences


def _snap(safe_rupees=2100):
    return _NS(available_contribution_paise=safe_rupees * 100)


def test_live_priority_with_remaining_surplus_is_caught():
    text = "Allocate the remaining ₹13,000 of the monthly surplus to a systematic investment plan"
    assert _wrong_invest_amount(text, _snap()) == [13000]


def test_other_invest_amounts_are_caught():
    assert _wrong_invest_amount("Start a SIP of ₹5,000.", _snap()) == [5000]
    assert _wrong_invest_amount("Put ₹10,000 into mutual funds each month.", _snap()) == [10000]


def test_safe_amount_and_plain_facts_are_kept():
    for text in ("Invest ₹2,100 a month in an index fund.",
                 "With a monthly surplus of ₹33,000 you can start building a 6-month cushion and then "
                 "focus on investments and other goals.",
                 "Keep ₹2,72,000 as an emergency fund before investing.",
                 "Your emergency fund gap is ₹2,72,000."):
        assert _wrong_invest_amount(text, _snap()) == [], text


def test_sentence_drop_keeps_the_rest():
    text = ("Your emergency fund is only 0.8 months of expenses. "
            "Put the remaining ₹13,000 into a SIP.")
    assert drop_wrong_invest_amount_sentences(text, _snap()) == "Your emergency fund is only 0.8 months of expenses."


def test_prompt_names_safe_amount_as_only_invest_amount():
    import inspect
    import agents.summary_agent as sa
    src = inspect.getsource(sa)
    assert "The only monthly amount to invest is the Monthly SIP above" in src

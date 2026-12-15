"""Dec 15 live-check leftovers: the summary does not speak of goals when Plan has none, and
statement imports carry their upload time so a file with unread dates is not listed as "? to ?"."""
from types import SimpleNamespace
from datetime import datetime

from backend.services import output_guard as og
from backend.services import goal_tracking_service as gts


LIVE_TEXT = ("You have built ₹40,000 in savings. Keep going toward your goals of a car, retirement, "
             "and peace of mind. Top up the emergency fund by ₹22,667 each month.")


def _results(message=LIVE_TEXT, summary="Your score is 61 (B). You have ₹25,000 left after expenses and EMIs."):
    return {"summary": {"executive_summary": summary, "personalized_message": message,
                        "top_priorities": [{"priority": 1, "action": "Top up the emergency fund"}]},
            "health": {"priority_actions": ["Keep your goals in view"]}}


def test_goal_sentence_dropped_and_plain_note_added():
    out = og.apply_no_plan_goals(_results())
    msg = out["summary"]["personalized_message"]
    assert "car, retirement" not in msg
    assert "You have built ₹40,000 in savings." in msg
    assert "Top up the emergency fund by ₹22,667 each month." in msg
    assert msg.endswith(og.NO_PLAN_GOALS_SENTENCE)
    # Other sections and the priorities are left alone.
    assert out["health"] == _results()["health"]
    assert out["summary"]["top_priorities"] == _results()["summary"]["top_priorities"]


def test_summary_without_goal_words_is_unchanged():
    res = _results(message="Top up the emergency fund by ₹22,667 each month.")
    assert og.apply_no_plan_goals(res) is res


def test_applying_twice_adds_the_note_once():
    once = og.apply_no_plan_goals(_results())
    twice = og.apply_no_plan_goals(once)
    assert twice["summary"]["personalized_message"].count(og.NO_PLAN_GOALS_SENTENCE) == 1


def test_goal_sentence_in_executive_summary_also_goes():
    res = _results(summary="Your score is 61 (B). Your goals of a car and retirement are within reach.")
    out = og.apply_no_plan_goals(res)
    assert out["summary"]["executive_summary"] == "Your score is 61 (B)."


def test_no_saved_goals_only_while_tracking_is_on(monkeypatch):
    monkeypatch.setattr(gts, "active", lambda: False)
    assert gts.no_saved_goals(None, 1) is False
    monkeypatch.setattr(gts, "active", lambda: True)
    monkeypatch.setattr(gts, "_goals", lambda db, owner: [])
    assert gts.no_saved_goals(None, 1) is True
    monkeypatch.setattr(gts, "_goals", lambda db, owner: [{"id": "g1"}])
    assert gts.no_saved_goals(None, 1) is False

    def boom(db, owner):
        raise RuntimeError("db down")
    monkeypatch.setattr(gts, "_goals", boom)
    assert gts.no_saved_goals(None, 1) is False


def test_statement_import_carries_its_upload_time():
    from backend.services import statement_service as ss
    fields = ('id', 'account_id', 'document_id', 'work_id', 'generation', 'revision', 'state', 'checkpoint',
              'parser_version', 'error_code', 'start_date', 'end_date', 'opening_paise', 'closing_paise',
              'difference_paise', 'business_commit_id')
    job = SimpleNamespace(**{f: None for f in fields})
    job.state, job.error_code = 'failed', None
    job.created_at = datetime(2026, 12, 15, 9, 30)
    out = ss.describe(job)
    assert out['created_at'] == '2026-12-15T09:30:00'

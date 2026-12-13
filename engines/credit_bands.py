"""The ONE table of credit-score bands Advisor uses, on the usual Indian 300 to 900 range.

The Credit page, the health score and the chat all read their band words from here, so a score is never
called "Good" in one place and "needs work" in another. Plain, educational words only: a band says where a
number sits on the range, not what any lender will decide. Keep in step with
frontend/app/src/views/money/creditShown.ts (CREDIT_BANDS); tests/credit/test_shown_score.py checks both.
"""

SCALE_MIN = 300
SCALE_MAX = 900
GOOD_FROM = 750            # 750 or more is generally seen as good in India
STALE_AFTER_DAYS = 90      # a dated entry older than this is shown as out of date

# (lowest, highest, key, label), lowest first. Together they cover 300 to 900 with no gaps.
BANDS = (
    (300, 549, "very_low", "Very low"),
    (550, 649, "low", "Low"),
    (650, 749, "fair", "Fair"),
    (750, 900, "good", "Good"),
)


def band_for(score):
    """The band for a score on the 300 to 900 range, or None (no score, or a number outside that range)."""
    if score is None or isinstance(score, bool):
        return None
    try:
        value = int(score)
    except (TypeError, ValueError):
        return None
    if value != score:
        return None
    for low, high, key, label in BANDS:
        if low <= value <= high:
            return {"key": key, "label": label, "min": low, "max": high, "range": f"{low} to {high}"}
    return None


def band_phrase(score):
    """'Fair band, 650 to 749' style words, or '' when the score has no band."""
    band = band_for(score)
    return f"{band['label']} band, {band['range']}" if band else ""


def bands_text():
    """All bands in one line, for prompts and help text."""
    return "; ".join(f"{label} {low} to {high}" for low, high, _key, label in BANDS)

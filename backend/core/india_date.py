"""India's calendar date for user-facing "not in the future" checks.

The server clock runs on UTC, which is still the day before until 05:30 IST, so ``date.today()`` would
refuse an entry dated India's today between midnight and 05:30. Users date their entries in India.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

INDIA = ZoneInfo('Asia/Kolkata')


def india_today() -> date:
    """Today's date in India."""
    return datetime.now(INDIA).date()

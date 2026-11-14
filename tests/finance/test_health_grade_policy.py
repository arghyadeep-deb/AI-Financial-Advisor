"""Health grade policy: the engine's bands are the single source; the frontend ScoreScale mirrors them (see charts/ScoreScale.tsx)."""
import pytest

from engines.financial_health_engine import FinancialHealthEngine


@pytest.mark.parametrize("score, grade", [
    (0, "D"), (49.9, "D"), (50, "C"), (59.9, "C"), (60, "B"), (69.9, "B"),
    (70, "B+"), (79.9, "B+"), (80, "A"), (81, "A"), (89.9, "A"), (90, "A+"), (100, "A+"),
])
def test_grade_bands_match_frontend_scale(score, grade):
    assert FinancialHealthEngine()._get_grade(score) == grade

"""Product limits for Indian savings products and tax sections, in one place.

Allocation (``engines/investment_engine.py``) and the chat output checks
(``backend/services/output_guard.py``) both read this table, so a monthly
amount larger than a product can take is never offered to that product.

Amounts are whole rupees per financial year (April to March) unless noted.
Sources: PPF Scheme 2019 (max Rs 1,50,000 a year, min Rs 500); Income Tax Act
s.80C (Rs 1,50,000 combined for ELSS, EPF/VPF employee share, PPF, NSC, SSY,
5-year tax-saver FD, life insurance premium and others), s.80CCE (80C + 80CCC
+ 80CCD(1) capped at Rs 1,50,000), s.80CCD(1B) (extra Rs 50,000 for NPS Tier 1,
over and above the 80C limit). These apply under the old tax regime; the new
regime does not allow 80C or 80CCD(1B).
"""
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class ProductLimit:
    key: str
    name: str
    annual_max_rupees: Optional[int]      # deposit cap per financial year (None: no deposit cap)
    annual_min_rupees: Optional[int] = None
    deduction_rupees: Optional[int] = None  # tax deduction cap that applies, when the cap is on the deduction
    note: str = ""

    @property
    def monthly_max_rupees(self) -> Optional[int]:
        return None if self.annual_max_rupees is None else self.annual_max_rupees // 12


SECTION_80C_LIMIT = 150_000
SECTION_80CCD_1B_LIMIT = 50_000

PRODUCT_LIMITS: Dict[str, ProductLimit] = {
    "ppf": ProductLimit("ppf", "PPF", annual_max_rupees=150_000, annual_min_rupees=500,
                        deduction_rupees=SECTION_80C_LIMIT,
                        note="PPF takes at most ₹1,50,000 a financial year (about ₹12,500 a month), "
                             "across all PPF accounts in your name."),
    "ssy": ProductLimit("ssy", "Sukanya Samriddhi", annual_max_rupees=150_000, annual_min_rupees=250,
                        deduction_rupees=SECTION_80C_LIMIT,
                        note="Sukanya Samriddhi takes at most ₹1,50,000 a financial year."),
    "elss": ProductLimit("elss", "ELSS", annual_max_rupees=None, deduction_rupees=SECTION_80C_LIMIT,
                         note="ELSS has no deposit cap, but its tax deduction shares the ₹1,50,000 "
                              "Section 80C limit with EPF, PPF and other 80C items."),
    "epf": ProductLimit("epf", "EPF/VPF", annual_max_rupees=None, deduction_rupees=SECTION_80C_LIMIT,
                        note="Your EPF/VPF contribution counts towards the same ₹1,50,000 Section 80C limit."),
    "nps": ProductLimit("nps", "NPS Tier 1", annual_max_rupees=None, deduction_rupees=SECTION_80CCD_1B_LIMIT,
                        note="NPS Tier 1 gets an extra deduction of up to ₹50,000 under Section 80CCD(1B), "
                             "on top of the ₹1,50,000 Section 80C limit (old tax regime only)."),
}


def limit(key: str) -> Optional[ProductLimit]:
    return PRODUCT_LIMITS.get(key)


def monthly_cap_rupees(key: str) -> Optional[int]:
    """Largest monthly amount a product can take (annual deposit cap / 12), or None when uncapped."""
    item = PRODUCT_LIMITS.get(key)
    return item.monthly_max_rupees if item else None


def cap_monthly(key: str, amount_rupees: int) -> tuple:
    """Split a monthly amount into (what the product can take, overflow that must go elsewhere)."""
    cap = monthly_cap_rupees(key)
    if cap is None or amount_rupees <= cap:
        return amount_rupees, 0
    return cap, amount_rupees - cap

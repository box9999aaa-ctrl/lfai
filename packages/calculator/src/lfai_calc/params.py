"""Legal parameters in one place, each with its source and verification status.

``verified=False`` means the value was taken from secondary sources and must be checked
against the official text (adilet.zan.kz) by a lawyer. Results computed with an unverified
parameter carry a warning so that nobody mistakes a draft number for a verified one.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class LegalParam:
    value: Decimal | int
    source: str
    verified: bool


# Calendar-year constants.
MRP_BY_YEAR: dict[int, LegalParam] = {
    2025: LegalParam(3932, "МРП на 2025 год (закон о республиканском бюджете)", True),
    2026: LegalParam(4325, "МРП на 2026 год (закон о республиканском бюджете)", True),
}

LIMITATION_YEARS = LegalParam(3, "ст. 178 ГК РК: общий срок исковой давности — три года", True)

# Duty rate for property claims, percent of the claim amount.
DUTY_RATE_LEGAL_ENTITY = LegalParam(
    Decimal("3"), "Налоговый кодекс РК: иск имущественного характера, юридические лица", True
)
DUTY_RATE_INDIVIDUAL = LegalParam(
    Decimal("1"), "Налоговый кодекс РК: иск имущественного характера, физические лица", True
)
# Share of the claim duty charged for a court order application.
DUTY_COURT_ORDER_SHARE = LegalParam(
    Decimal("0.5"),
    "Заявление о выдаче судебного приказа — 50 % ставки иска (вторичный источник)",
    False,
)
# Rounding of the duty to whole tenge.
DUTY_ROUNDING = LegalParam(
    1, "Округление госпошлины до целого тенге (практика, не проверено)", False
)

# Days before expiry at which a claim is flagged as urgent.
LIMITATION_CRITICAL_DAYS = 90

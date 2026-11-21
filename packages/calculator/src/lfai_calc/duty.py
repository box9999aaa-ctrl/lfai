"""State duty (государственная пошлина) for a property claim."""

from __future__ import annotations

from decimal import Decimal

from lfai_calc.errors import CalculationError
from lfai_calc.models import DutyResult, Plaintiff, Procedure
from lfai_calc.money import HUNDRED, fmt_money, fmt_percent, round_tenge
from lfai_calc.params import (
    DUTY_COURT_ORDER_SHARE,
    DUTY_RATE_INDIVIDUAL,
    DUTY_RATE_LEGAL_ENTITY,
)


def calculate_duty(claim_amount: Decimal, plaintiff: Plaintiff, procedure: Procedure) -> DutyResult:
    if claim_amount < 0:
        raise CalculationError("claim amount cannot be negative")
    base_rate = Decimal(
        (DUTY_RATE_LEGAL_ENTITY if plaintiff == "legal_entity" else DUTY_RATE_INDIVIDUAL).value
    )
    rate = base_rate
    share_note = ""
    if procedure == "court_order":
        rate = base_rate * Decimal(DUTY_COURT_ORDER_SHARE.value)
        share_note = " (судебный приказ: 50 % ставки иска)"
    amount = round_tenge(claim_amount * rate / HUNDRED)
    formula = f"{fmt_money(claim_amount)} × {fmt_percent(rate)}{share_note} = {fmt_money(amount)}"
    return DutyResult(amount=amount, rate_percent=rate, claim_amount=claim_amount, formula=formula)
